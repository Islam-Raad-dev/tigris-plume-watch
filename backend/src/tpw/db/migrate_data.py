"""Safe, read-only-source copy from local SQLite (`data/tpw.db`) into PostgreSQL/Neon (T3.3)."""

from __future__ import annotations

import logging
import math
import sqlite3
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from sqlalchemy import Engine, Table, create_engine, delete, func, inspect, select
from sqlalchemy.dialects import postgresql as pg_dialect
from sqlalchemy.dialects import sqlite as sqlite_dialect
from sqlalchemy.engine import make_url
from sqlalchemy.types import JSON

from tpw.db.models import (
    Assessment,
    Feature,
    JobRun,
    Label,
    ModelRun,
    PrecomputedArtifact,
    PrecomputedPreview,
    RainDay,
    Scene,
)
from tpw.db.session import create_db_engine, redact_database_url, upgrade_database

logger = logging.getLogger(__name__)

# Strict foreign-key topological order (parents before children).
COPY_TABLES: tuple[tuple[Table, int], ...] = (
    (Scene.__table__, 200),
    (ModelRun.__table__, 100),
    (RainDay.__table__, 500),
    (Feature.__table__, 200),
    (Label.__table__, 200),
    (Assessment.__table__, 200),
    (PrecomputedArtifact.__table__, 20),
    (PrecomputedPreview.__table__, 1),
    (JobRun.__table__, 200),
)


@dataclass(frozen=True, slots=True)
class TableCopySummary:
    """Row counts verified before/after copying one table."""

    table_name: str
    source_rows: int
    copied_rows: int
    target_rows: int


@dataclass(frozen=True, slots=True)
class DatabaseCopyReport:
    """Summary of a full read-only-source database copy."""

    source_path: str
    target_url_redacted: str
    dry_run: bool
    replace_existing: bool
    tables: tuple[TableCopySummary, ...]


def _sanitize_json_value(value: Any) -> Any:
    """Convert non-finite floats to `None` so PostgreSQL strict JSON never rejects a payload."""
    if isinstance(value, float):
        return value if math.isfinite(value) else None
    if isinstance(value, dict):
        return {k: _sanitize_json_value(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_sanitize_json_value(item) for item in value]
    return value


def _create_readonly_sqlite_engine(sqlite_path: Path) -> Engine:
    resolved = sqlite_path.expanduser().resolve()
    if not resolved.is_file():
        raise FileNotFoundError(f"Source SQLite database not found: {resolved}")
    uri = f"file:{resolved.as_posix()}?mode=ro"

    def _connect() -> sqlite3.Connection:
        return sqlite3.connect(uri, uri=True)

    return create_engine("sqlite://", creator=_connect, future=True)


def _assert_not_same_sqlite_file(source_path: Path, target_database_url: str) -> None:
    target_url = make_url(target_database_url)
    if target_url.get_backend_name() != "sqlite":
        return
    if not target_url.database or target_url.database == ":memory:":
        return
    if source_path.expanduser().resolve() == Path(target_url.database).expanduser().resolve():
        raise ValueError("Source SQLite path and target database URL point to the same file.")


def _upsert_batch(
    conn: Any,
    dialect_name: str,
    table: Table,
    rows: list[dict[str, Any]],
) -> None:
    if not rows:
        return
    pk_cols = [col.name for col in table.primary_key.columns]
    non_pk_cols = [col.name for col in table.columns if col.name not in pk_cols]

    if dialect_name == "postgresql":
        stmt = pg_dialect.insert(table).values(rows)
        if non_pk_cols:
            stmt = stmt.on_conflict_do_update(
                index_elements=pk_cols,
                set_={name: stmt.excluded[name] for name in non_pk_cols},
            )
        else:
            stmt = stmt.on_conflict_do_nothing(index_elements=pk_cols)
        conn.execute(stmt)
    elif dialect_name == "sqlite":
        stmt = sqlite_dialect.insert(table).values(rows)
        if non_pk_cols:
            stmt = stmt.on_conflict_do_update(
                index_elements=pk_cols,
                set_={name: stmt.excluded[name] for name in non_pk_cols},
            )
        else:
            stmt = stmt.on_conflict_do_nothing(index_elements=pk_cols)
        conn.execute(stmt)
    else:
        raise ValueError(f"Unsupported target dialect for safe copy: {dialect_name!r}")


def copy_sqlite_to_target(
    source_sqlite_path: Path,
    target_database_url: str,
    *,
    run_migrations: bool = True,
    replace_existing: bool = False,
    dry_run: bool = False,
) -> DatabaseCopyReport:
    """Safely copy all TPW tables from a read-only SQLite file into PostgreSQL/Neon or SQLite.

    Safety properties:
    - Source SQLite is opened strictly read-only (`?mode=ro`) and never modified.
    - Target password is always redacted in logs and reports.
    - Default mode (`replace_existing=False`) is idempotent upsert (`ON CONFLICT DO UPDATE`),
      safe to re-run after network interruptions without creating duplicates or wiping newer rows.
    - Every copied table's post-commit target row count is verified against source row counts.
    """
    resolved_src = Path(source_sqlite_path).expanduser().resolve()
    _assert_not_same_sqlite_file(resolved_src, target_database_url)
    redacted_target = redact_database_url(target_database_url)

    src_engine = _create_readonly_sqlite_engine(resolved_src)
    try:
        src_tables = set(inspect(src_engine).get_table_names())
        source_counts: dict[str, int] = {}
        with src_engine.connect() as src_conn:
            for table, _batch_size in COPY_TABLES:
                if table.name not in src_tables:
                    source_counts[table.name] = 0
                    continue
                cnt = int(src_conn.scalar(select(func.count()).select_from(table)) or 0)
                source_counts[table.name] = cnt

        if dry_run:
            summaries = tuple(
                TableCopySummary(
                    table_name=table.name,
                    source_rows=source_counts[table.name],
                    copied_rows=0,
                    target_rows=0,
                )
                for table, _ in COPY_TABLES
            )
            logger.info(
                "Dry-run copy check: source=%s -> target=%s (%s)",
                resolved_src,
                redacted_target,
                ", ".join(f"{s.table_name}={s.source_rows}" for s in summaries),
            )
            return DatabaseCopyReport(
                source_path=str(resolved_src),
                target_url_redacted=redacted_target,
                dry_run=True,
                replace_existing=replace_existing,
                tables=summaries,
            )

        if run_migrations:
            logger.info("Running Alembic upgrade head on target %s", redacted_target)
            upgrade_database(target_database_url, revision="head")

        dst_engine = create_db_engine(target_database_url, use_null_pool=True)
        try:
            dialect_name = dst_engine.dialect.name
            if replace_existing:
                logger.warning(
                    "Clearing existing rows in reverse FK order on target %s (--replace)",
                    redacted_target,
                )
                with dst_engine.begin() as dst_conn:
                    for table, _ in reversed(COPY_TABLES):
                        dst_conn.execute(delete(table))

            summaries_list: list[TableCopySummary] = []
            with src_engine.connect() as src_conn:
                for table, batch_size in COPY_TABLES:
                    src_count = source_counts[table.name]
                    if table.name not in src_tables:
                        logger.warning(
                            "Table %s not present in source SQLite; skipping.",
                            table.name,
                        )
                        with dst_engine.connect() as dst_conn:
                            dst_count = int(
                                dst_conn.scalar(select(func.count()).select_from(table)) or 0
                            )
                        summaries_list.append(
                            TableCopySummary(
                                table_name=table.name,
                                source_rows=0,
                                copied_rows=0,
                                target_rows=dst_count,
                            )
                        )
                        continue

                    json_col_names = {
                        col.name for col in table.columns if isinstance(col.type, JSON)
                    }
                    copied = 0
                    result = src_conn.execute(select(table))
                    while True:
                        chunk = result.mappings().fetchmany(batch_size)
                        if not chunk:
                            break
                        payload_rows: list[dict[str, Any]] = []
                        for row_map in chunk:
                            row_dict = dict(row_map)
                            for jcol in json_col_names:
                                if row_dict.get(jcol) is not None:
                                    row_dict[jcol] = _sanitize_json_value(row_dict[jcol])
                            payload_rows.append(row_dict)
                        with dst_engine.begin() as dst_conn:
                            _upsert_batch(dst_conn, dialect_name, table, payload_rows)
                        copied += len(payload_rows)

                    with dst_engine.connect() as dst_conn:
                        dst_count = int(
                            dst_conn.scalar(select(func.count()).select_from(table)) or 0
                        )

                    if replace_existing and dst_count != src_count:
                        raise RuntimeError(
                            f"Row-count verification failed for {table.name}: "
                            f"source={src_count}, target={dst_count}"
                        )
                    if not replace_existing and dst_count < src_count:
                        raise RuntimeError(
                            f"Row-count verification failed for {table.name}: "
                            f"target={dst_count} < source={src_count}"
                        )

                    logger.info(
                        "Copied table %s: source=%d copied=%d target=%d",
                        table.name,
                        src_count,
                        copied,
                        dst_count,
                    )
                    summaries_list.append(
                        TableCopySummary(
                            table_name=table.name,
                            source_rows=src_count,
                            copied_rows=copied,
                            target_rows=dst_count,
                        )
                    )

            return DatabaseCopyReport(
                source_path=str(resolved_src),
                target_url_redacted=redacted_target,
                dry_run=False,
                replace_existing=replace_existing,
                tables=tuple(summaries_list),
            )
        finally:
            dst_engine.dispose()
    finally:
        src_engine.dispose()

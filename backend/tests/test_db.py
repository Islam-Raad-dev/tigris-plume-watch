"""Tests for PRD P8 database schema and Alembic migrations (T1.1)."""

from __future__ import annotations

import ssl
from datetime import UTC, date, datetime, timedelta, timezone
from io import StringIO
from pathlib import Path

import pytest
from alembic import command
from sqlalchemy import inspect
from sqlalchemy.dialects import postgresql
from sqlalchemy.exc import IntegrityError
from sqlalchemy.schema import CreateTable

from tpw.db.migrate_data import COPY_TABLES, copy_sqlite_to_target
from tpw.db.models import (
    Assessment,
    Base,
    Feature,
    JobRun,
    Label,
    ModelRun,
    PrecomputedArtifact,
    PrecomputedPreview,
    RainDay,
    Scene,
)
from tpw.db.session import (
    create_db_engine,
    downgrade_database,
    get_alembic_config,
    make_session_factory,
    normalize_database_url,
    redact_database_url,
    upgrade_database,
)

EXPECTED_TABLES = {
    "scene",
    "feature",
    "label",
    "rain_day",
    "model_run",
    "assessment",
    "precomputed_artifact",
    "precomputed_preview",
    "job_run",
}
DROPPED_TELEGRAM_TABLES = {"subscriber", "alert"}


def test_upgrade_from_empty_creates_all_prd_p8_tables(tmp_path: Path) -> None:
    db_path = tmp_path / "empty.db"
    db_url = f"sqlite:///{db_path}"

    upgrade_database(db_url)

    engine = create_db_engine(db_url)
    try:
        inspector = inspect(engine)
        tables = set(inspector.get_table_names())
        assert EXPECTED_TABLES.issubset(tables)
        assert DROPPED_TELEGRAM_TABLES.isdisjoint(tables)
        assert "alembic_version" in tables

        assert {"id", "acquired_at", "platform", "cloud", "valid", "reject_reason"}.issubset(
            {c["name"] for c in inspector.get_columns("scene")}
        )
        assert {"scene_id", "version", "values"}.issubset(
            {c["name"] for c in inspector.get_columns("feature")}
        )
        assert {"scene_id", "cls", "labeled_at", "pass", "source", "notes"}.issubset(
            {c["name"] for c in inspector.get_columns("label")}
        )
        assert {"date", "mm", "source"}.issubset(
            {c["name"] for c in inspector.get_columns("rain_day")}
        )
        assert {"id", "params", "train_range", "created_at"}.issubset(
            {c["name"] for c in inspector.get_columns("model_run")}
        )
        assert {"date", "state", "scene_id", "model_run_id", "reasons"}.issubset(
            {c["name"] for c in inspector.get_columns("assessment")}
        )
        assert {
            "id",
            "job_name",
            "trigger",
            "as_of_date",
            "started_at",
            "finished_at",
            "status",
            "assessment_state",
            "counts",
            "error_reason",
        }.issubset({c["name"] for c in inspector.get_columns("job_run")})
    finally:
        engine.dispose()


def test_upgrade_from_0002_drops_telegram_tables_and_preserves_data(tmp_path: Path) -> None:
    db_url = f"sqlite:///{tmp_path / 'existing_0002.db'}"
    upgrade_database(db_url, revision="0002_add_label_source")

    engine = create_db_engine(db_url)
    try:
        before_tables = set(inspect(engine).get_table_names())
        assert DROPPED_TELEGRAM_TABLES.issubset(before_tables)
        session_factory = make_session_factory(engine)
        with session_factory() as session:
            scene = Scene(
                id="S2C_38SMB_20260405_0_L2A",
                acquired_at=datetime(2026, 4, 5, 8, 0, tzinfo=UTC),
                platform="sentinel-2c",
                cloud=0.5,
                valid=True,
                reject_reason=None,
            )
            session.add(scene)
            session.flush()
            session.add(
                Assessment(
                    date=date(2026, 4, 5),
                    state="CHECK_NOW",
                    scene_id=scene.id,
                    model_run_id=None,
                    reasons=["CHECK_NOW_ANOMALOUS_AND_WIDE"],
                )
            )
            session.commit()
    finally:
        engine.dispose()

    upgrade_database(db_url, revision="head")

    engine = create_db_engine(db_url)
    try:
        after_tables = set(inspect(engine).get_table_names())
        assert EXPECTED_TABLES.issubset(after_tables)
        assert DROPPED_TELEGRAM_TABLES.isdisjoint(after_tables)
        session_factory = make_session_factory(engine)
        with session_factory() as session:
            assert session.get(Scene, "S2C_38SMB_20260405_0_L2A") is not None
            saved_assessment = session.get(Assessment, date(2026, 4, 5))
            assert saved_assessment is not None
            assert saved_assessment.state == "CHECK_NOW"
    finally:
        engine.dispose()


def test_downgrade_to_base_and_reupgrade_succeeds(tmp_path: Path) -> None:
    db_url = f"sqlite:///{tmp_path / 'roundtrip.db'}"
    upgrade_database(db_url)
    downgrade_database(db_url, "base")

    engine = create_db_engine(db_url)
    try:
        tables_after_down = set(inspect(engine).get_table_names())
        assert EXPECTED_TABLES.isdisjoint(tables_after_down)
    finally:
        engine.dispose()

    upgrade_database(db_url)
    engine = create_db_engine(db_url)
    try:
        tables_after_up = set(inspect(engine).get_table_names())
        assert EXPECTED_TABLES.issubset(tables_after_up)
        assert DROPPED_TELEGRAM_TABLES.isdisjoint(tables_after_up)
    finally:
        engine.dispose()


def test_foreign_key_constraints_enforced_in_sqlite(tmp_path: Path) -> None:
    db_url = f"sqlite:///{tmp_path / 'fk.db'}"
    upgrade_database(db_url)
    engine = create_db_engine(db_url)
    session_factory = make_session_factory(engine)
    try:
        with session_factory() as session:
            session.add(
                Feature(
                    scene_id="NONEXISTENT_SCENE",
                    version="b0",
                    values={"dn_over_up": 0.95},
                )
            )
            with pytest.raises(IntegrityError):
                session.commit()
    finally:
        engine.dispose()


def test_utc_datetimes_and_full_model_roundtrip(tmp_path: Path) -> None:
    db_url = f"sqlite:///{tmp_path / 'models.db'}"
    upgrade_database(db_url)
    engine = create_db_engine(db_url)
    session_factory = make_session_factory(engine)

    baghdad_tz = timezone(timedelta(hours=3))
    acquired_local = datetime(2026, 4, 5, 10, 50, 0, tzinfo=baghdad_tz)

    try:
        with session_factory() as session:
            scene = Scene(
                id="S2A_38SMB_20260405_0_L2A",
                acquired_at=acquired_local,
                platform="sentinel-2a",
                cloud=1.2,
                valid=True,
                reject_reason=None,
            )
            run = ModelRun(
                id="b0-frozen",
                params={"thr_rz": 1.5},
                train_range="2024-05-30..2026-05-25",
                created_at=datetime(2026, 12, 26, 14, 0, tzinfo=UTC),
            )
            session.add_all([scene, run])
            session.flush()

            session.add_all(
                [
                    Feature(
                        scene_id=scene.id,
                        version="b0",
                        values={"dn_over_up": 0.615, "rz_dark": 3.52},
                    ),
                    Label(
                        scene_id=scene.id,
                        cls="wide",
                        labeled_at=datetime(2026, 12, 26, 14, 5, tzinfo=UTC),
                        pass_num=1,
                    ),
                    Label(
                        scene_id=scene.id,
                        cls="wide",
                        labeled_at=datetime(2026, 12, 26, 15, 5, tzinfo=UTC),
                        pass_num=2,
                    ),
                    RainDay(
                        date=date(2026, 3, 22),
                        mm=37.1,
                        source="open-meteo-archive",
                    ),
                    Assessment(
                        date=date(2026, 4, 5),
                        state="CHECK_NOW",
                        scene_id=scene.id,
                        model_run_id=run.id,
                        reasons=["wide_plume", "rz_dark_exceeded"],
                    ),
                ]
            )
            session.commit()

        with session_factory() as session:
            loaded_scene = session.get(Scene, "S2A_38SMB_20260405_0_L2A")
            assert loaded_scene is not None
            assert loaded_scene.acquired_at.tzinfo == UTC
            assert loaded_scene.acquired_at == datetime(2026, 4, 5, 7, 50, 0, tzinfo=UTC)

            labels = session.query(Label).filter_by(scene_id=loaded_scene.id).all()
            assert sorted(lbl.pass_num for lbl in labels) == [1, 2]

            loaded_assessment = session.get(Assessment, date(2026, 4, 5))
            assert loaded_assessment is not None
            assert loaded_assessment.state == "CHECK_NOW"
    finally:
        engine.dispose()


def test_postgres_neon_url_normalization_tls_and_alembic_percent_password() -> None:
    neon_url = (
        "postgresql://neondb_owner:p%40ss%25secret@ep-cool-rain-123456-pooler."
        "eu-central-1.aws.neon.tech/neondb?sslmode=require&channel_binding=require"
    )
    norm_url, connect_args = normalize_database_url(neon_url)
    assert norm_url.drivername == "postgresql+pg8000"
    assert "sslmode" not in norm_url.query
    assert "channel_binding" not in norm_url.query
    assert "ssl_context" in connect_args
    ctx = connect_args["ssl_context"]
    assert isinstance(ctx, ssl.SSLContext)
    assert ctx.verify_mode == ssl.CERT_REQUIRED
    assert ctx.check_hostname is True
    assert connect_args["timeout"] == pytest.approx(30.0)

    # Legacy postgres:// scheme also normalizes to pg8000 with strict TLS
    legacy_url, legacy_args = normalize_database_url("postgres://u:pw@db.neon.tech/tpw")
    assert legacy_url.drivername == "postgresql+pg8000"
    assert legacy_args["ssl_context"].verify_mode == ssl.CERT_REQUIRED
    assert legacy_args["ssl_context"].check_hostname is True

    # verify-ca checks CA without hostname verification
    _, vca_args = normalize_database_url("postgresql://u:pw@db.example.com/tpw?sslmode=verify-ca")
    assert vca_args["ssl_context"].verify_mode == ssl.CERT_REQUIRED
    assert vca_args["ssl_context"].check_hostname is False

    # localhost without sslmode or explicit sslmode=disable omits SSLContext
    _, local_args = normalize_database_url("postgresql://u:pw@localhost:5432/tpw")
    assert "ssl_context" not in local_args
    _, disabled_args = normalize_database_url("postgresql://u:pw@db.example.com/tpw?sslmode=disable")
    assert "ssl_context" not in disabled_args

    # Unknown sslmode fails loudly
    with pytest.raises(ValueError, match="Unsupported PostgreSQL sslmode"):
        normalize_database_url("postgresql://u:pw@db.example.com/tpw?sslmode=invalid")

    # SQLite URL stays untouched
    sqlite_url, sqlite_args = normalize_database_url("sqlite:///data/tpw.db")
    assert sqlite_url.get_backend_name() == "sqlite"
    assert sqlite_args == {}

    # Redaction never leaks password
    redacted = redact_database_url(neon_url)
    assert "secret" not in redacted
    assert "p%40ss" not in redacted
    assert "***" in redacted

    # Alembic config accepts %-encoded passwords and compiles offline Postgres DDL cleanly
    buf = StringIO()
    cfg = get_alembic_config(neon_url)
    cfg.config_file_name = None
    cfg.output_buffer = buf
    command.upgrade(cfg, "head", sql=True)
    ddl_sql = buf.getvalue()
    assert "CREATE TABLE scene" in ddl_sql
    assert "CREATE TABLE precomputed_artifact" in ddl_sql
    assert "CREATE TABLE precomputed_preview" in ddl_sql
    assert "CREATE TABLE job_run" in ddl_sql
    assert "BYTEA" in ddl_sql
    assert "DROP TABLE alert" in ddl_sql


def test_postgres_dialect_compiles_all_tables_and_upserts_offline() -> None:
    dialect = postgresql.dialect()
    for table in Base.metadata.sorted_tables:
        ddl = str(CreateTable(table).compile(dialect=dialect))
        assert f"CREATE TABLE {table.name}" in ddl

    for table, _batch_size in COPY_TABLES:
        pk_cols = [col.name for col in table.primary_key.columns]
        non_pk_cols = [col.name for col in table.columns if col.name not in pk_cols]
        stmt = postgresql.insert(table)
        upsert = stmt.on_conflict_do_update(
            index_elements=pk_cols,
            set_={name: stmt.excluded[name] for name in non_pk_cols},
        )
        compiled = str(upsert.compile(dialect=dialect))
        assert "ON CONFLICT" in compiled
        assert "DO UPDATE SET" in compiled


def test_safe_sqlite_copy_is_readonly_idempotent_and_verifies_counts(tmp_path: Path) -> None:
    src_path = tmp_path / "source.db"
    dst_path = tmp_path / "target.db"
    src_url = f"sqlite:///{src_path}"
    dst_url = f"sqlite:///{dst_path}"

    upgrade_database(src_url)
    src_engine = create_db_engine(src_url)
    src_sf = make_session_factory(src_engine)
    png_sample = b"\x89PNG\r\n\x1a\nFAKE_PRECOMPUTED_PNG_BYTES"
    try:
        with src_sf() as session:
            scene = Scene(
                id="S2C_38SMB_20260405_0_L2A",
                acquired_at=datetime(2026, 4, 5, 8, 0, tzinfo=UTC),
                platform="sentinel-2c",
                cloud=0.5,
                valid=True,
                reject_reason=None,
                orbit="R135",
                assets_json={"red": "https://example.test/B04.tif"},
            )
            run = ModelRun(
                id="m1_iforest_v1",
                params={"n_estimators": 300},
                train_range="2018-01-02..2026-12-23",
            )
            session.add_all([scene, run])
            session.flush()
            session.add_all(
                [
                    Feature(
                        scene_id=scene.id,
                        version="f3_v1",
                        values={"valid": True, "dn_over_up": 0.55},
                    ),
                    Label(
                        scene_id=scene.id,
                        pass_num=1,
                        cls="wide",
                        labeled_at=datetime(2026, 12, 26, 12, 0, tzinfo=UTC),
                        source="ai_consensus_5round",
                    ),
                    RainDay(date=date(2026, 4, 5), mm=12.5, source="open-meteo-archive"),
                    Assessment(
                        date=date(2026, 4, 5),
                        state="CHECK_NOW",
                        scene_id=scene.id,
                        model_run_id=run.id,
                        reasons=["CHECK_NOW_ANOMALOUS_AND_WIDE"],
                    ),
                    PrecomputedArtifact(
                        key="status_snapshot",
                        fingerprint="abc123",
                        model_run_id=run.id,
                        payload={"state": "CHECK_NOW"},
                    ),
                    PrecomputedPreview(
                        scene_id=scene.id,
                        png_bytes=png_sample,
                        width_px=609,
                        height_px=718,
                        resolution_m=10,
                        bounds_wgs84=[44.475, 33.19, 44.54, 33.255],
                        size_bytes=len(png_sample),
                    ),
                    JobRun(
                        id="2026-04-05-sample",
                        job_name="daily_pipeline",
                        trigger="workflow_dispatch",
                        as_of_date=date(2026, 4, 5),
                        started_at=datetime(2026, 4, 5, 15, 17, tzinfo=UTC),
                        finished_at=datetime(2026, 4, 5, 15, 17, 45, tzinfo=UTC),
                        status="success",
                        assessment_state="CHECK_NOW",
                        counts={"scenes_found": 1, "scenes_new": 1},
                        error_reason=None,
                    ),
                ]
            )
            session.commit()
    finally:
        src_engine.dispose()

    # Refuses copying a file onto itself
    with pytest.raises(ValueError, match="same file"):
        copy_sqlite_to_target(src_path, src_url)

    # Dry run does not create target file
    dry = copy_sqlite_to_target(src_path, dst_url, dry_run=True)
    assert dry.dry_run is True
    assert not dst_path.exists()
    assert {t.table_name: t.source_rows for t in dry.tables}["precomputed_preview"] == 1

    src_bytes_before = src_path.read_bytes()

    # First real copy succeeds and matches all 8 tables
    rep1 = copy_sqlite_to_target(src_path, dst_url)
    assert src_path.read_bytes() == src_bytes_before
    for item in rep1.tables:
        assert item.source_rows == 1
        assert item.copied_rows == 1
        assert item.target_rows == 1

    # Second copy is idempotent (zero duplicates)
    rep2 = copy_sqlite_to_target(src_path, dst_url)
    for item in rep2.tables:
        assert item.target_rows == 1

    # Verify binary PNG and UTC timestamp fidelity in target
    dst_engine = create_db_engine(dst_url)
    dst_sf = make_session_factory(dst_engine)
    try:
        with dst_sf() as session:
            copied_prev = session.get(PrecomputedPreview, "S2C_38SMB_20260405_0_L2A")
            assert copied_prev is not None
            assert copied_prev.png_bytes == png_sample
            assert copied_prev.size_bytes == len(png_sample)
            copied_scene = session.get(Scene, "S2C_38SMB_20260405_0_L2A")
            assert copied_scene is not None
            assert copied_scene.acquired_at == datetime(2026, 4, 5, 8, 0, tzinfo=UTC)
    finally:
        dst_engine.dispose()

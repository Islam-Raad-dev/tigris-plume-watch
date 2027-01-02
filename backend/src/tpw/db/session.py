"""Database engine, PostgreSQL/Neon TLS normalization, session factory, and Alembic helpers."""

from __future__ import annotations

import ssl
from pathlib import Path
from typing import Any

import certifi
from alembic import command
from alembic.config import Config
from sqlalchemy import Engine, create_engine, event, pool
from sqlalchemy.engine import URL, make_url
from sqlalchemy.orm import Session, sessionmaker

from tpw.config import get_settings

MIGRATIONS_DIR = Path(__file__).resolve().parent / "migrations"
_LOCAL_PG_HOSTS = frozenset({"localhost", "127.0.0.1", "::1"})
_PG_CONNECT_TIMEOUT_SECONDS = 30.0
_PG_POOL_RECYCLE_SECONDS = 300


def _ensure_sqlite_parent_dir(database_url: str) -> None:
    url = make_url(database_url)
    if url.get_backend_name() != "sqlite":
        return
    if not url.database or url.database == ":memory:":
        return
    Path(url.database).expanduser().resolve().parent.mkdir(parents=True, exist_ok=True)


def redact_database_url(database_url: str) -> str:
    """Return a log-safe database URL with any password replaced by `***`."""
    try:
        return make_url(database_url).render_as_string(hide_password=True)
    except Exception:
        return "<unparseable-database-url>"


def _extract_single_query_param(query: dict[str, Any], key: str) -> str | None:
    raw = query.pop(key, None)
    if raw is None:
        return None
    if isinstance(raw, (list, tuple)):
        return str(raw[-1]).strip() if raw else None
    return str(raw).strip()


def normalize_database_url(database_url: str) -> tuple[URL, dict[str, Any]]:
    """Normalize SQLite or PostgreSQL/Neon URLs and return `(sqlalchemy_url, connect_args)`.

    - Keeps SQLite URLs untouched (default locally and in tests).
    - Rewrites `postgres://` and `postgresql://` to pure-Python `postgresql+pg8000://`.
    - Strips libpq-only query parameters (`sslmode`, `channel_binding`) unsupported by `pg8000`
      and enforces strict TLS via Python `SSLContext` using `certifi`'s CA bundle (CA + hostname
      verification equivalent to `sslmode=verify-full`, matching Neon's security guidance).
    """
    url = make_url(database_url)
    backend = url.get_backend_name()
    if backend == "sqlite":
        return url, {}

    if backend not in {"postgresql", "postgres"}:
        return url, {}

    drivername = url.drivername
    if drivername in {"postgres", "postgresql"}:
        drivername = "postgresql+pg8000"

    if drivername != "postgresql+pg8000":
        return url, {}

    query: dict[str, Any] = dict(url.query)
    sslmode = (_extract_single_query_param(query, "sslmode") or "").lower()
    # Neon console URLs include `channel_binding=require`; pg8000 does not accept it as a kwarg.
    # Strict `certifi` CA + hostname verification below provides equivalent MITM protection.
    _extract_single_query_param(query, "channel_binding")
    timeout_raw = _extract_single_query_param(query, "connect_timeout")

    connect_args: dict[str, Any] = {
        "timeout": float(timeout_raw) if timeout_raw else _PG_CONNECT_TIMEOUT_SECONDS,
    }

    host = (url.host or "").lower()
    is_local = host in _LOCAL_PG_HOSTS
    if sslmode == "disable" or (not sslmode and is_local):
        pass
    elif sslmode == "verify-ca":
        ctx = ssl.create_default_context(cafile=certifi.where())
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_REQUIRED
        connect_args["ssl_context"] = ctx
    elif sslmode in {"", "require", "verify-full", "prefer", "allow"}:
        ctx = ssl.create_default_context(cafile=certifi.where())
        ctx.check_hostname = True
        ctx.verify_mode = ssl.CERT_REQUIRED
        connect_args["ssl_context"] = ctx
    else:
        raise ValueError(f"Unsupported PostgreSQL sslmode: {sslmode!r}")

    normalized = url.set(drivername=drivername, query=query)
    return normalized, connect_args


def create_db_engine(
    database_url: str | None = None,
    *,
    use_null_pool: bool = False,
) -> Engine:
    """Create a SQLAlchemy engine for SQLite (default) or PostgreSQL/Neon with strict TLS."""
    raw_url = database_url or get_settings().database_url
    _ensure_sqlite_parent_dir(raw_url)
    normalized_url, connect_args = normalize_database_url(raw_url)

    engine_kwargs: dict[str, Any] = {"future": True}
    if connect_args:
        engine_kwargs["connect_args"] = connect_args

    if normalized_url.get_backend_name() == "postgresql":
        if use_null_pool:
            engine_kwargs["poolclass"] = pool.NullPool
        else:
            # Recover cleanly from Neon's 5-minute scale-to-zero idle suspend.
            engine_kwargs["pool_pre_ping"] = True
            engine_kwargs["pool_recycle"] = _PG_POOL_RECYCLE_SECONDS
            engine_kwargs["pool_size"] = 2
            engine_kwargs["max_overflow"] = 3
    elif use_null_pool:
        engine_kwargs["poolclass"] = pool.NullPool

    engine = create_engine(normalized_url, **engine_kwargs)

    if engine.dialect.name == "sqlite":

        @event.listens_for(engine, "connect")
        def _set_sqlite_pragma(dbapi_connection: Any, _connection_record: Any) -> None:
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

    return engine


def make_session_factory(engine: Engine) -> sessionmaker[Session]:
    """Return a configured SQLAlchemy sessionmaker."""
    return sessionmaker(bind=engine, autoflush=False, expire_on_commit=False, future=True)


def get_alembic_config(database_url: str | None = None) -> Config:
    """Build an Alembic Config pointing at the packaged migrations directory.

    Passes the raw URL via `cfg.attributes` and escapes `%` in `sqlalchemy.url` so
    URL-encoded PostgreSQL passwords containing `%` never trigger ConfigParser errors.
    """
    url = database_url or get_settings().database_url
    _ensure_sqlite_parent_dir(url)
    cfg = Config()
    cfg.set_main_option("script_location", str(MIGRATIONS_DIR))
    cfg.set_main_option("sqlalchemy.url", url.replace("%", "%%"))
    cfg.attributes["database_url"] = url
    return cfg


def upgrade_database(database_url: str | None = None, revision: str = "head") -> None:
    """Apply Alembic migrations up to the target revision."""
    cfg = get_alembic_config(database_url)
    command.upgrade(cfg, revision)


def downgrade_database(database_url: str | None = None, revision: str = "base") -> None:
    """Revert Alembic migrations down to the target revision."""
    cfg = get_alembic_config(database_url)
    command.downgrade(cfg, revision)

"""Database engine, session factory, and Alembic migration helpers."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from alembic import command
from alembic.config import Config
from sqlalchemy import Engine, create_engine, event
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session, sessionmaker

from tpw.config import get_settings

MIGRATIONS_DIR = Path(__file__).resolve().parent / "migrations"


def _ensure_sqlite_parent_dir(database_url: str) -> None:
    url = make_url(database_url)
    if url.get_backend_name() != "sqlite":
        return
    if not url.database or url.database == ":memory:":
        return
    Path(url.database).expanduser().resolve().parent.mkdir(parents=True, exist_ok=True)


def create_db_engine(database_url: str | None = None) -> Engine:
    """Create a SQLAlchemy engine with SQLite foreign-key enforcement enabled."""
    url = database_url or get_settings().database_url
    _ensure_sqlite_parent_dir(url)
    engine = create_engine(url, future=True)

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
    """Build an Alembic Config pointing at the packaged migrations directory."""
    url = database_url or get_settings().database_url
    _ensure_sqlite_parent_dir(url)
    cfg = Config()
    cfg.set_main_option("script_location", str(MIGRATIONS_DIR))
    cfg.set_main_option("sqlalchemy.url", url)
    return cfg


def upgrade_database(database_url: str | None = None, revision: str = "head") -> None:
    """Apply Alembic migrations up to the target revision."""
    cfg = get_alembic_config(database_url)
    command.upgrade(cfg, revision)


def downgrade_database(database_url: str | None = None, revision: str = "base") -> None:
    """Revert Alembic migrations down to the target revision."""
    cfg = get_alembic_config(database_url)
    command.downgrade(cfg, revision)

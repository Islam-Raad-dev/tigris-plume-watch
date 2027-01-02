"""Alembic migration environment for Tigris Plume Watch."""

from __future__ import annotations

import os
from logging.config import fileConfig

from alembic import context

from tpw.config import get_settings
from tpw.db.models import Base
from tpw.db.session import create_db_engine, normalize_database_url

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


def _resolve_url() -> str:
    attr_url = config.attributes.get("database_url")
    if isinstance(attr_url, str) and attr_url.strip():
        return attr_url.strip()
    env_url = os.getenv("TPW_DATABASE_URL")
    configured = config.get_main_option("sqlalchemy.url")
    if configured and configured != "sqlite:///data/tpw.db":
        return configured
    if env_url:
        return env_url
    return configured or get_settings().database_url


def run_migrations_offline() -> None:
    """Run migrations in offline mode without an active DB connection."""
    raw_url = _resolve_url()
    normalized_url, _ = normalize_database_url(raw_url)
    url_str = normalized_url.render_as_string(hide_password=False)
    context.configure(
        url=url_str,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        render_as_batch=normalized_url.get_backend_name() == "sqlite",
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Run migrations in online mode using a SQLAlchemy engine."""
    url = _resolve_url()
    connectable = create_db_engine(url, use_null_pool=True)
    try:
        with connectable.connect() as connection:
            context.configure(
                connection=connection,
                target_metadata=target_metadata,
                render_as_batch=connection.dialect.name == "sqlite",
            )
            with context.begin_transaction():
                context.run_migrations()
    finally:
        connectable.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()

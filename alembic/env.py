
"""Alembic migration environment."""

from __future__ import annotations

import os

from alembic import context
from sqlalchemy import engine_from_config, pool

from src.database import Base
from src.database.engine import normalize_database_url
import src.database.models  # noqa: F401

config = context.config

database_url = os.getenv("DATABASE_URL")

if database_url:
    if database_url.startswith(
        ("postgres://", "postgresql://", "postgresql+psycopg://")
    ):
        database_url = normalize_database_url(database_url)

    config.set_main_option(
        "sqlalchemy.url",
        database_url.replace("%", "%%"),
    )

target_metadata = Base.metadata


def run_migrations_offline() -> None:
    url = config.get_main_option("sqlalchemy.url")

    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    connectable = engine_from_config(
        config.get_section(config.config_ini_section) or {},
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    try:
        with connectable.connect() as connection:
            context.configure(
                connection=connection,
                target_metadata=target_metadata,
                compare_type=True,
            )

            with context.begin_transaction():
                context.run_migrations()
    finally:
        connectable.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()

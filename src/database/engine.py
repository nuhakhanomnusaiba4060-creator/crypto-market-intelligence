"""PostgreSQL engine configuration and lifecycle management."""

from __future__ import annotations

from functools import lru_cache

from sqlalchemy import create_engine
from sqlalchemy.engine import Engine

from config.settings import settings


class DatabaseConfigurationError(ValueError):
    """Raised when database configuration is missing or invalid."""


def normalize_database_url(database_url: str) -> str:
    """Normalize PostgreSQL URLs to use the installed Psycopg 3 driver."""

    url = database_url.strip()

    if not url:
        raise DatabaseConfigurationError(
            "DATABASE_URL is not configured."
        )

    if url.startswith("postgres://"):
        return url.replace(
            "postgres://",
            "postgresql+psycopg://",
            1,
        )

    if url.startswith("postgresql://"):
        return url.replace(
            "postgresql://",
            "postgresql+psycopg://",
            1,
        )

    if url.startswith("postgresql+psycopg://"):
        return url

    raise DatabaseConfigurationError(
        "Only PostgreSQL URLs using Psycopg 3 are supported."
    )


def create_database_engine(
    database_url: str | None = None,
) -> Engine:
    """Create a PostgreSQL engine without connecting immediately."""

    resolved_url = (
        settings.database_url
        if database_url is None
        else database_url
    )

    normalized_url = normalize_database_url(resolved_url)

    return create_engine(
        normalized_url,
        pool_pre_ping=True,
        pool_recycle=1800,
    )


@lru_cache(maxsize=1)
def get_engine() -> Engine:
    """Return the application-wide cached database engine."""

    return create_database_engine()


def dispose_database_engine() -> None:
    """Dispose the cached engine and clear the engine cache."""

    if get_engine.cache_info().currsize:
        get_engine().dispose()

    get_engine.cache_clear()

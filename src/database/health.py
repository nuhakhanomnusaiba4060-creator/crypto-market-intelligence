"""Database connectivity and health checks."""

from __future__ import annotations

from dataclasses import dataclass
from time import perf_counter

from sqlalchemy import text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import SQLAlchemyError

from src.database.engine import (
    DatabaseConfigurationError,
    get_engine,
)


@dataclass(frozen=True)
class DatabaseHealth:
    """Result of a database health check."""

    connected: bool
    status: str
    latency_ms: float | None = None


def check_database_health(
    engine: Engine | None = None,
) -> DatabaseHealth:
    """Execute SELECT 1 and report database connectivity."""

    try:
        database_engine = engine if engine is not None else get_engine()
    except DatabaseConfigurationError:
        return DatabaseHealth(
            connected=False,
            status="not_configured",
        )

    started = perf_counter()

    try:
        with database_engine.connect() as connection:
            connection.execute(text("SELECT 1"))

        latency = (perf_counter() - started) * 1000

        return DatabaseHealth(
            connected=True,
            status="connected",
            latency_ms=round(latency, 2),
        )

    except SQLAlchemyError:
        return DatabaseHealth(
            connected=False,
            status="connection_failed",
        )

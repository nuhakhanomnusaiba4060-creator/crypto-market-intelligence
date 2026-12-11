"""Tests for the database foundation."""

import pytest

from sqlalchemy import create_engine, text

from src.database.base import Base
from src.database.engine import (
    DatabaseConfigurationError,
    normalize_database_url,
)
from src.database.health import check_database_health
from src.database.session import (
    create_session_factory,
    session_scope,
)


def test_normalize_postgres_url():
    result = normalize_database_url(
        "postgres://user:pass@localhost:5432/testdb"
    )

    assert result.startswith("postgresql+psycopg://")


def test_normalize_postgresql_url():
    result = normalize_database_url(
        "postgresql://user:pass@localhost:5432/testdb"
    )

    assert result.startswith("postgresql+psycopg://")


def test_keep_psycopg_url_unchanged():
    url = "postgresql+psycopg://user:pass@localhost/testdb"

    assert normalize_database_url(url) == url


def test_reject_empty_database_url():
    with pytest.raises(DatabaseConfigurationError):
        normalize_database_url("")


def test_reject_unsupported_database_url():
    with pytest.raises(DatabaseConfigurationError):
        normalize_database_url("sqlite:///test.db")


def test_database_health_with_sqlite_test_engine():
    engine = create_engine("sqlite:///:memory:")

    try:
        result = check_database_health(engine)

        assert result.connected is True
        assert result.status == "connected"
        assert result.latency_ms is not None
    finally:
        engine.dispose()


def test_session_factory_and_session_scope():
    engine = create_engine("sqlite:///:memory:")
    factory = create_session_factory(engine)

    try:
        with session_scope(factory) as session:
            result = session.execute(
                text("SELECT 1")
            ).scalar_one()

            assert result == 1
    finally:
        engine.dispose()


def test_base_is_sqlalchemy_declarative_base():
    assert hasattr(Base, "metadata")
    assert Base.metadata is not None

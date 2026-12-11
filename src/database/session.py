"""Database session factory and transaction-safe session scope."""

from __future__ import annotations

from contextlib import contextmanager
from functools import lru_cache
from collections.abc import Iterator

from sqlalchemy.orm import Session, sessionmaker

from src.database.engine import get_engine


def create_session_factory(engine):
    """Create a session factory bound to the supplied engine."""

    return sessionmaker(
        bind=engine,
        autoflush=False,
        autocommit=False,
        expire_on_commit=False,
    )


@lru_cache(maxsize=1)
def get_session_factory():
    """Return the cached application session factory."""

    return create_session_factory(get_engine())


@contextmanager
def session_scope(
    session_factory=None,
) -> Iterator[Session]:
    """Provide a session with rollback on errors and guaranteed cleanup.

    Transactions are not committed automatically. Application
    services must explicitly commit successful write operations.
    """

    factory = session_factory or get_session_factory()
    session = factory()

    try:
        yield session
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()

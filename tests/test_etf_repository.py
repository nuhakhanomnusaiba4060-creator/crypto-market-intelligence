
"""Tests for ETF flow database repository."""

from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from src.database.base import Base
from src.database.models import DataSource, EtfFlow
from src.database.repositories.etf import EtfFlowRepository


@pytest.fixture
def session():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)

    with Session(engine) as db_session:
        yield db_session

    engine.dispose()


@pytest.fixture
def repository(session):
    return EtfFlowRepository(session)


def test_save_etf_flow(repository, session):
    observed_at = datetime.now(timezone.utc)

    record = repository.save_flow(
        ticker="IBIT",
        asset_symbol="BTC",
        net_flow=125.5,
        inflow=150.0,
        outflow=24.5,
        aum=5000000000,
        observed_at=observed_at,
        payload={"provider": "test"},
    )

    session.flush()

    assert record.id is not None
    assert record.ticker == "IBIT"
    assert record.asset_symbol == "BTC"
    assert float(record.net_flow) == 125.5


def test_save_flow_updates_existing_record(repository, session):
    observed_at = datetime.now(timezone.utc)

    first = repository.save_flow(
        ticker="IBIT",
        asset_symbol="BTC",
        net_flow=100,
        observed_at=observed_at,
    )

    session.flush()
    original_id = first.id

    updated = repository.save_flow(
        ticker="ibit",
        asset_symbol="BTC",
        net_flow=200,
        aum=1000000,
        observed_at=observed_at,
    )

    session.flush()

    assert updated.id == original_id
    assert float(updated.net_flow) == 200
    assert float(updated.aum) == 1000000

    records = repository.get_flow_history("IBIT")

    assert len(records) == 1


def test_btc_and_eth_records_are_separate(repository, session):
    observed_at = datetime.now(timezone.utc)

    repository.save_flow(
        ticker="IBIT",
        asset_symbol="BTC",
        net_flow=100,
        observed_at=observed_at,
    )

    repository.save_flow(
        ticker="ETHA",
        asset_symbol="ETH",
        net_flow=50,
        observed_at=observed_at,
    )

    session.flush()

    assert len(repository.get_flow_history("IBIT")) == 1
    assert len(repository.get_flow_history("ETHA")) == 1


def test_get_history_with_date_filters(repository, session):
    now = datetime.now(timezone.utc)

    repository.save_flow(
        ticker="IBIT",
        net_flow=100,
        observed_at=now - timedelta(days=2),
    )

    repository.save_flow(
        ticker="IBIT",
        net_flow=200,
        observed_at=now - timedelta(days=1),
    )

    repository.save_flow(
        ticker="IBIT",
        net_flow=300,
        observed_at=now,
    )

    session.flush()

    records = repository.get_flow_history(
        "IBIT",
        start=now - timedelta(days=1),
        end=now,
    )

    assert len(records) == 2
    assert records[0].observed_at == now


def test_history_respects_limit(repository, session):
    now = datetime.now(timezone.utc)

    for day in range(5):
        repository.save_flow(
            ticker="IBIT",
            net_flow=day * 10,
            observed_at=now - timedelta(days=day),
        )

    session.flush()

    records = repository.get_flow_history(
        "IBIT",
        limit=2,
    )

    assert len(records) == 2


def test_invalid_ticker_is_rejected(repository):
    with pytest.raises(ValueError):
        repository.save_flow(
            ticker=" ",
            observed_at=datetime.now(timezone.utc),
        )

    with pytest.raises(ValueError):
        repository.get_flow_history(" ")


def test_missing_required_fields_are_rejected(repository):
    with pytest.raises(ValueError):
        repository.save_flow(
            net_flow=100,
        )


def test_invalid_observed_at_is_rejected(repository):
    with pytest.raises(ValueError):
        repository.save_flow(
            ticker="IBIT",
            observed_at="2026-12-14",
        )


def test_invalid_history_limit_is_rejected(repository):
    with pytest.raises(ValueError):
        repository.get_flow_history("IBIT", limit=0)

    with pytest.raises(ValueError):
        repository.get_flow_history("IBIT", limit=1001)


def test_source_relationship_is_preserved(repository, session):
    source = DataSource(
        source_key="etf-test",
        name="ETF Test Provider",
        source_type="test",
    )
    session.add(source)
    session.flush()

    record = repository.save_flow(
        ticker="IBIT",
        asset_symbol="BTC",
        net_flow=100,
        source_id=source.id,
        observed_at=datetime.now(timezone.utc),
    )

    session.flush()

    assert record.source_id == source.id

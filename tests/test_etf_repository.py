
from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from src.database.base import Base
from src.database.models import DataSource
from src.database.repositories.etf import EtfFlowRepository


@pytest.fixture
def session():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(bind=engine)
    TestingSession = sessionmaker(bind=engine)

    db = TestingSession()
    try:
        yield db
    finally:
        db.close()
        engine.dispose()


@pytest.fixture
def repository(session):
    return EtfFlowRepository(session)


@pytest.fixture
def source(session):
    item = DataSource(
        source_key="test-etf-source",
        name="Test ETF Source",
        source_type="api",
        base_url="https://example.com",
    )
    session.add(item)
    session.flush()
    return item


def test_save_flow(repository, source):
    record = repository.save_flow(
        ticker="ibit",
        asset_symbol="BTC",
        net_flow=100,
        inflow=150,
        outflow=50,
        aum=1000,
        observed_at=datetime.now(timezone.utc),
        source_id=source.id,
    )

    assert record.ticker == "IBIT"
    assert record.net_flow == 100


def test_update_existing_flow(repository):
    observed_at = datetime.now(timezone.utc)

    first = repository.save_flow(
        ticker="IBIT",
        net_flow=100,
        observed_at=observed_at,
    )

    second = repository.save_flow(
        ticker="IBIT",
        net_flow=200,
        observed_at=observed_at,
    )

    assert first.id == second.id
    assert second.net_flow == 200


def test_btc_and_eth_records(repository):
    observed_at = datetime.now(timezone.utc)

    btc = repository.save_flow(
        ticker="IBIT",
        asset_symbol="BTC",
        net_flow=100,
        observed_at=observed_at,
    )

    eth = repository.save_flow(
        ticker="ETHA",
        asset_symbol="ETH",
        net_flow=200,
        observed_at=observed_at,
    )

    assert btc.ticker == "IBIT"
    assert eth.ticker == "ETHA"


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

    latest_time = records[0].observed_at
    if latest_time.tzinfo is None:
        latest_time = latest_time.replace(tzinfo=timezone.utc)

    assert latest_time == now


def test_get_history_limit(repository):
    for index in range(5):
        repository.save_flow(
            ticker="IBIT",
            net_flow=index * 100,
            observed_at=datetime.now(timezone.utc) + timedelta(seconds=index),
        )

    records = repository.get_flow_history("IBIT", limit=2)
    assert len(records) == 2


def test_invalid_ticker(repository):
    with pytest.raises((ValueError, TypeError)):
        repository.get_flow_history("")


def test_missing_required_fields(repository):
    with pytest.raises((ValueError, TypeError)):
        repository.save_flow(net_flow=100)


def test_invalid_observed_at(repository):
    with pytest.raises((ValueError, TypeError)):
        repository.save_flow(
            ticker="IBIT",
            observed_at="invalid-date",
        )


def test_invalid_history_limit(repository):
    with pytest.raises((ValueError, TypeError)):
        repository.get_flow_history("IBIT", limit=0)

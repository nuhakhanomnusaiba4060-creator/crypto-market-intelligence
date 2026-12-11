"""Tests for database repositories."""

from datetime import datetime, timedelta, timezone

import pytest

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from src.database import Base
from src.database.repositories import (
    AssetRepository,
    DataSourceRepository,
    MacroDataRepository,
    MarketDataRepository,
    NewsRepository,
    OnChainMetricRepository,
)


@pytest.fixture
def session():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)

    with Session(engine) as db:
        yield db
        db.rollback()

    Base.metadata.drop_all(engine)
    engine.dispose()


def test_asset_crud_and_symbol_lookup(session):
    repo = AssetRepository(session)

    asset = repo.create(symbol="BTC", name="Bitcoin")

    assert repo.get_by_id(asset.id).symbol == "BTC"
    assert repo.get_by_symbol("btc").name == "Bitcoin"

    repo.update(asset, name="Bitcoin Updated")
    assert repo.get_by_symbol("BTC").name == "Bitcoin Updated"

    repo.delete(asset)
    assert repo.get_by_symbol("BTC") is None


def test_asset_pagination_and_count(session):
    repo = AssetRepository(session)

    repo.create(symbol="BTC", name="Bitcoin")
    repo.create(symbol="ETH", name="Ethereum")
    repo.create(symbol="SOL", name="Solana")

    assert repo.count() == 3
    assert len(repo.list_records(offset=0, limit=2)) == 2
    assert len(repo.list_records(offset=2, limit=2)) == 1


def test_asset_active_filter(session):
    repo = AssetRepository(session)

    repo.create(symbol="BTC", name="Bitcoin", is_active=True)
    repo.create(symbol="OLD", name="Old Asset", is_active=False)

    assert len(repo.list_active()) == 1


def test_invalid_pagination_is_rejected(session):
    repo = AssetRepository(session)

    with pytest.raises(ValueError):
        repo.list_records(offset=-1)

    with pytest.raises(ValueError):
        repo.list_records(limit=1001)


def test_unknown_filter_is_rejected(session):
    repo = AssetRepository(session)

    with pytest.raises(ValueError):
        repo.list_records(unknown_column="value")


def test_data_source_lookup(session):
    repo = DataSourceRepository(session)

    repo.create(
        source_key="defillama",
        name="DeFiLlama",
        source_type="api",
    )

    assert repo.get_by_key("defillama").name == "DeFiLlama"


def test_market_candle_upsert(session):
    repo = MarketDataRepository(session)
    asset = AssetRepository(session).create(
        symbol="BTC",
        name="Bitcoin",
    )
    timestamp = datetime(2026, 1, 1, tzinfo=timezone.utc)

    first = repo.save_candle(
        asset_id=asset.id,
        timeframe="1h",
        candle_open_time=timestamp,
        open_price=100,
        high_price=110,
        low_price=95,
        close_price=105,
        volume=1000,
    )

    second = repo.save_candle(
        asset_id=asset.id,
        timeframe="1h",
        candle_open_time=timestamp,
        open_price=100,
        high_price=115,
        low_price=95,
        close_price=112,
        volume=1200,
    )

    assert first.id == second.id
    assert repo.count() == 1
    assert float(second.close_price) == 112


def test_market_time_range_query(session):
    repo = MarketDataRepository(session)
    asset = AssetRepository(session).create(
        symbol="ETH",
        name="Ethereum",
    )

    start = datetime(2026, 1, 1, tzinfo=timezone.utc)

    for day in range(3):
        repo.create(
            asset_id=asset.id,
            timeframe="1d",
            candle_open_time=start + timedelta(days=day),
            open_price=100,
            high_price=110,
            low_price=95,
            close_price=105,
            volume=1000,
        )

    results = repo.get_candles(
        asset.id,
        "1d",
        start=start,
        end=start + timedelta(days=1),
    )

    assert len(results) == 2


def test_news_upsert_by_external_id(session):
    repo = NewsRepository(session)

    first = repo.save_news(
        external_id="news-001",
        title="Original headline",
        category="market",
    )

    second = repo.save_news(
        external_id="news-001",
        title="Updated headline",
        category="market",
    )

    assert first.id == second.id
    assert repo.count() == 1
    assert second.title == "Updated headline"


def test_news_without_external_id_is_not_deduplicated(session):
    repo = NewsRepository(session)

    repo.save_news(title="Article A", category="market")
    repo.save_news(title="Article B", category="market")

    assert repo.count() == 2


def test_onchain_metric_upsert(session):
    repo = OnChainMetricRepository(session)
    timestamp = datetime(2026, 1, 1, tzinfo=timezone.utc)

    first = repo.save_metric(
        metric_name="active_addresses",
        metric_value=100,
        observed_at=timestamp,
    )

    second = repo.save_metric(
        metric_name="active_addresses",
        metric_value=150,
        observed_at=timestamp,
    )

    assert first.id == second.id
    assert repo.count() == 1
    assert float(second.metric_value) == 150


def test_macro_observation_upsert(session):
    repo = MacroDataRepository(session)
    timestamp = datetime(2026, 1, 1, tzinfo=timezone.utc)

    first = repo.save_observation(
        indicator="DXY",
        value=102,
        observed_at=timestamp,
    )

    second = repo.save_observation(
        indicator="DXY",
        value=103,
        observed_at=timestamp,
    )

    assert first.id == second.id
    assert repo.count() == 1
    assert float(second.value) == 103


def test_time_range_history(session):
    repo = MacroDataRepository(session)
    start = datetime(2026, 1, 1, tzinfo=timezone.utc)

    for day in range(3):
        repo.create(
            indicator="DXY",
            value=100 + day,
            observed_at=start + timedelta(days=day),
        )

    results = repo.get_history(
        "DXY",
        start=start,
        end=start + timedelta(days=1),
    )

    assert len(results) == 2

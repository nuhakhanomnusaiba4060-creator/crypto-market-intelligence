"""Tests for initial database schema and ORM models."""

from datetime import datetime, timezone

import pytest

from sqlalchemy import create_engine, inspect
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from src.database import (
    Asset,
    Base,
    DataSource,
    MacroData,
    MarketData,
    News,
    OnChainMetric,
)


@pytest.fixture
def engine():
    database_engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(database_engine)

    yield database_engine

    Base.metadata.drop_all(database_engine)
    database_engine.dispose()


def test_all_expected_tables_exist(engine):
    table_names = set(inspect(engine).get_table_names())

    assert {
        "assets",
        "data_sources",
        "market_data",
        "news",
        "onchain_metrics",
        "macro_data",
    }.issubset(table_names)


def test_asset_can_be_created(engine):
    with Session(engine) as session:
        asset = Asset(
            symbol="BTC",
            name="Bitcoin",
        )
        session.add(asset)
        session.commit()

        assert asset.id is not None
        assert asset.is_active is True


def test_duplicate_asset_symbol_is_rejected(engine):
    with Session(engine) as session:
        session.add_all([
            Asset(symbol="BTC", name="Bitcoin"),
            Asset(symbol="BTC", name="Duplicate Bitcoin"),
        ])

        with pytest.raises(IntegrityError):
            session.commit()


def test_market_data_can_be_created(engine):
    with Session(engine) as session:
        asset = Asset(symbol="BTC", name="Bitcoin")
        session.add(asset)
        session.flush()

        candle_time = datetime(2026, 1, 1, tzinfo=timezone.utc)

        candle = MarketData(
            asset_id=asset.id,
            timeframe="1h",
            open_price=100,
            high_price=110,
            low_price=95,
            close_price=105,
            volume=1000,
            candle_open_time=candle_time,
        )

        session.add(candle)
        session.commit()

        assert candle.id is not None


def test_duplicate_market_candle_is_rejected(engine):
    with Session(engine) as session:
        asset = Asset(symbol="ETH", name="Ethereum")
        session.add(asset)
        session.flush()

        candle_time = datetime(2026, 1, 1, tzinfo=timezone.utc)

        def make_candle():
            return MarketData(
                asset_id=asset.id,
                timeframe="1h",
                open_price=100,
                high_price=110,
                low_price=95,
                close_price=105,
                volume=1000,
                candle_open_time=candle_time,
            )

        session.add(make_candle())
        session.commit()

        session.add(make_candle())

        with pytest.raises(IntegrityError):
            session.commit()


def test_data_source_can_be_created(engine):
    with Session(engine) as session:
        source = DataSource(
            source_key="defillama",
            name="DeFiLlama",
            source_type="api",
        )
        session.add(source)
        session.commit()

        assert source.id is not None


def test_news_can_be_created(engine):
    with Session(engine) as session:
        news = News(
            title="Example crypto market news",
            category="market",
        )
        session.add(news)
        session.commit()

        assert news.id is not None


def test_onchain_metric_can_be_created(engine):
    with Session(engine) as session:
        metric = OnChainMetric(
            metric_name="active_addresses",
            metric_value=1200,
            observed_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
        )
        session.add(metric)
        session.commit()

        assert metric.id is not None


def test_macro_data_can_be_created(engine):
    with Session(engine) as session:
        metric = MacroData(
            indicator="DXY",
            value=102.5,
            observed_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
        )
        session.add(metric)
        session.commit()

        assert metric.id is not None


def test_all_six_models_are_registered():
    assert len(Base.metadata.tables) >= 6
    assert Asset.__tablename__ == "assets"
    assert MarketData.__tablename__ == "market_data"
    assert News.__tablename__ == "news"
    assert OnChainMetric.__tablename__ == "onchain_metrics"
    assert MacroData.__tablename__ == "macro_data"
    assert DataSource.__tablename__ == "data_sources"


"""Tests for Binance Spot market data collection."""

from datetime import datetime, timezone

import httpx
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from src.database import Base
from src.data_sources.binance_spot import BinanceSpotCollector


def make_collector(handler):
    collector = BinanceSpotCollector(workers=2)
    collector.client.close()
    collector.client = httpx.Client(
        transport=httpx.MockTransport(handler),
        timeout=5,
    )
    return collector


def exchange_symbol(
    symbol,
    base,
    *,
    status="TRADING",
    spot=True,
    permissions=None,
    permission_sets=None,
):
    return {
        "symbol": symbol,
        "baseAsset": base,
        "quoteAsset": "USDT",
        "status": status,
        "isSpotTradingAllowed": spot,
        "permissions": permissions or [],
        "permissionSets": permission_sets or [["SPOT"]],
    }


def ticker(symbol, volume):
    return {
        "symbol": symbol,
        "quoteVolume": str(volume),
    }


def candle():
    # Fixed historical timestamp: same closed candle on every API call.
    opened = 1_700_000_000_000
    closed = opened + 3_599_999

    return [
        opened,
        "100",
        "110",
        "95",
        "105",
        "1000",
        closed,
        "105000",
        500,
        "500",
        "50000",
        "0",
    ]


def test_stock_and_leveraged_tokens_are_excluded():
    valid = exchange_symbol("BTCUSDT", "BTC")
    stock = exchange_symbol("TSLAUSDT", "TSLA")
    leveraged = exchange_symbol("BTCUPUSDT", "BTCUP")
    halted = exchange_symbol(
        "OLDUSDT",
        "OLD",
        status="HALT",
    )
    not_spot = exchange_symbol(
        "MARGINUSDT",
        "MARGIN",
        spot=False,
    )

    assert BinanceSpotCollector._is_valid_spot_symbol(valid)
    assert not BinanceSpotCollector._is_valid_spot_symbol(stock)
    assert not BinanceSpotCollector._is_valid_spot_symbol(leveraged)
    assert not BinanceSpotCollector._is_valid_spot_symbol(halted)
    assert not BinanceSpotCollector._is_valid_spot_symbol(not_spot)


def test_permission_sets_must_include_spot():
    spot_symbol = exchange_symbol(
        "BTCUSDT",
        "BTC",
        permission_sets=[["SPOT", "MARGIN"]],
    )
    margin_only = exchange_symbol(
        "ETHUSDT",
        "ETH",
        permission_sets=[["MARGIN"]],
    )

    assert BinanceSpotCollector._is_valid_spot_symbol(
        spot_symbol
    )
    assert not BinanceSpotCollector._is_valid_spot_symbol(
        margin_only
    )


def test_top_symbols_are_ranked_by_quote_volume():
    def handler(request):
        if request.url.path.endswith("/exchangeInfo"):
            return httpx.Response(
                200,
                json={
                    "symbols": [
                        exchange_symbol("BTCUSDT", "BTC"),
                        exchange_symbol("ETHUSDT", "ETH"),
                        exchange_symbol("TSLAUSDT", "TSLA"),
                    ]
                },
            )

        if request.url.path.endswith("/ticker/24hr"):
            return httpx.Response(
                200,
                json=[
                    ticker("BTCUSDT", 1000),
                    ticker("ETHUSDT", 3000),
                    ticker("TSLAUSDT", 9000),
                ],
            )

        return httpx.Response(404)

    collector = make_collector(handler)

    try:
        result = collector.get_top_spot_symbols(limit=2)
    finally:
        collector.close()

    assert [item["symbol"] for item in result] == [
        "ETHUSDT",
        "BTCUSDT",
    ]


def test_invalid_limit_is_rejected():
    collector = BinanceSpotCollector()

    try:
        with pytest.raises(ValueError):
            collector.get_top_spot_symbols(limit=501)

        with pytest.raises(ValueError):
            collector.get_top_spot_symbols(limit=0)
    finally:
        collector.close()


def test_database_collection_and_candle_upsert():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)

    def handler(request):
        path = request.url.path

        if path.endswith("/exchangeInfo"):
            return httpx.Response(
                200,
                json={
                    "symbols": [
                        exchange_symbol("BTCUSDT", "BTC")
                    ]
                },
            )

        if path.endswith("/ticker/24hr"):
            return httpx.Response(
                200,
                json=[ticker("BTCUSDT", 1000000)],
            )

        if path.endswith("/klines"):
            assert request.url.params["symbol"] == "BTCUSDT"
            assert request.url.params["interval"] == "1h"
            return httpx.Response(200, json=[candle()])

        return httpx.Response(404)

    collector = make_collector(handler)

    try:
        with Session(engine) as session:
            first = collector.collect(
                session,
                limit=1,
                timeframe="1h",
            )

            second = collector.collect(
                session,
                limit=1,
                timeframe="1h",
            )

            assert first["status"] == "SUCCESS"
            assert first["collected"] == 1
            assert first["failed"] == 0

            assert second["status"] == "SUCCESS"
            assert second["collected"] == 1

            from src.database.models import Asset, MarketData

            assert session.query(Asset).count() == 1
            assert session.query(MarketData).count() == 1

    finally:
        collector.close()
        Base.metadata.drop_all(engine)
        engine.dispose()

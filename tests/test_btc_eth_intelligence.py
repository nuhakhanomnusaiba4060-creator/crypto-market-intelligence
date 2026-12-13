
from __future__ import annotations

import pytest

from src.research.btc_eth import (
    analyze_asset,
    analyze_btc_eth,
    moving_average,
)


def test_moving_average() -> None:
    assert moving_average([1, 2, 3, 4, 5], 3) == 4.0


def test_moving_average_invalid_period() -> None:
    assert moving_average([1, 2, 3], 0) is None


def test_moving_average_insufficient_data() -> None:
    assert moving_average([1, 2, 3], 5) is None


def test_moving_average_rejects_invalid_values() -> None:
    assert moving_average([1, 2, float("nan")], 3) is None


def test_analyze_asset_rejects_unsupported_symbol() -> None:
    with pytest.raises(ValueError):
        analyze_asset("SOL", [1.0] * 200)


def test_analyze_asset_insufficient_history() -> None:
    result = analyze_asset("BTC", [100.0] * 30)

    assert result["ma20"] == 100.0
    assert result["ma50"] is None
    assert result["ma200"] is None
    assert result["short_term_trend"] == "UNKNOWN"
    assert result["long_term_trend"] == "UNKNOWN"
    assert result["risk_level"] == "UNKNOWN"


def test_analyze_asset_bullish_structure() -> None:
    prices = [float(value) for value in range(1, 201)]

    result = analyze_asset("BTC", prices)

    assert result["short_term_trend"] == "BULLISH"
    assert result["long_term_trend"] == "BULLISH"
    assert result["risk_level"] == "LOW"
    assert result["ma20"] is not None
    assert result["ma50"] is not None
    assert result["ma200"] is not None


def test_analyze_asset_bearish_structure() -> None:
    prices = [float(value) for value in range(200, 0, -1)]

    result = analyze_asset("ETH", prices)

    assert result["short_term_trend"] == "BEARISH"
    assert result["long_term_trend"] == "BEARISH"
    assert result["risk_level"] == "HIGH"


def test_analyze_asset_mixed_structure() -> None:
    prices = [100.0] * 200

    result = analyze_asset("BTC", prices)

    assert result["short_term_trend"] == "MIXED"
    assert result["long_term_trend"] == "NEUTRAL"
    assert result["risk_level"] == "MODERATE"


def test_invalid_prices_are_excluded() -> None:
    prices = [100.0] * 199 + [0, -1, float("nan")]

    result = analyze_asset("BTC", prices)

    assert result["historical_candle_count"] == 199
    assert result["current_price"] == 100.0


def test_analyze_btc_eth_relative_performance() -> None:
    prices = [float(value) for value in range(1, 201)]

    result = analyze_btc_eth(
        prices,
        prices,
        btc_change_24h_pct=2.0,
        eth_change_24h_pct=5.0,
    )

    assert result["eth_vs_btc_24h_performance_pct"] == 3.0
    assert result["btc"]["symbol"] == "BTC"
    assert result["eth"]["symbol"] == "ETH"


def test_relative_performance_requires_both_changes() -> None:
    prices = [float(value) for value in range(1, 201)]

    result = analyze_btc_eth(
        prices,
        prices,
        btc_change_24h_pct=2.0,
    )

    assert result["eth_vs_btc_24h_performance_pct"] is None

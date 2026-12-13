
"""BTC and ETH market intelligence."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from math import isfinite
from typing import Any


def _number(value: Any) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        result = float(value)
        return result if isfinite(result) else None
    except (TypeError, ValueError, OverflowError):
        return None


def moving_average(values: Sequence[float], period: int) -> float | None:
    if period <= 0 or len(values) < period:
        return None

    selected = [_number(value) for value in values[-period:]]

    if any(value is None for value in selected):
        return None

    return sum(selected) / period


def analyze_asset(
    symbol: str,
    prices: Sequence[float],
    *,
    volume_24h: float | None = None,
    market_cap: float | None = None,
    change_24h_pct: float | None = None,
) -> dict[str, Any]:
    """Analyze price trend using supplied historical closing prices."""

    symbol = symbol.strip().upper()

    if symbol not in {"BTC", "ETH"}:
        raise ValueError("Only BTC and ETH are supported.")

    clean_prices = [
        value for item in prices
        if (value := _number(item)) is not None and value > 0
    ]

    current_price = clean_prices[-1] if clean_prices else None

    ma20 = moving_average(clean_prices, 20)
    ma50 = moving_average(clean_prices, 50)
    ma200 = moving_average(clean_prices, 200)

    trend = "UNKNOWN"

    if current_price is not None and ma20 is not None and ma50 is not None:
        if current_price > ma20 > ma50:
            trend = "BULLISH"
        elif current_price < ma20 < ma50:
            trend = "BEARISH"
        else:
            trend = "MIXED"

    if ma50 is not None and ma200 is not None:
        if ma50 < ma200:
            long_term_trend = "BEARISH"
        elif ma50 > ma200:
            long_term_trend = "BULLISH"
        else:
            long_term_trend = "NEUTRAL"
    else:
        long_term_trend = "UNKNOWN"

    risk = "UNKNOWN"

    if trend == "BEARISH" and long_term_trend == "BEARISH":
        risk = "HIGH"
    elif trend == "BEARISH" or long_term_trend == "BEARISH":
        risk = "ELEVATED"
    elif trend == "BULLISH" and long_term_trend == "BULLISH":
        risk = "LOW"
    elif trend != "UNKNOWN":
        risk = "MODERATE"

    return {
        "symbol": symbol,
        "current_price": current_price,
        "change_24h_pct": _number(change_24h_pct),
        "volume_24h": _number(volume_24h),
        "market_cap": _number(market_cap),
        "ma20": ma20,
        "ma50": ma50,
        "ma200": ma200,
        "short_term_trend": trend,
        "long_term_trend": long_term_trend,
        "risk_level": risk,
        "historical_candle_count": len(clean_prices),
    }


def analyze_btc_eth(
    btc_prices: Sequence[float],
    eth_prices: Sequence[float],
    *,
    btc_volume_24h: float | None = None,
    eth_volume_24h: float | None = None,
    btc_market_cap: float | None = None,
    eth_market_cap: float | None = None,
    btc_change_24h_pct: float | None = None,
    eth_change_24h_pct: float | None = None,
) -> dict[str, Any]:
    """Analyze BTC and ETH and compare their supplied market data."""

    btc = analyze_asset(
        "BTC",
        btc_prices,
        volume_24h=btc_volume_24h,
        market_cap=btc_market_cap,
        change_24h_pct=btc_change_24h_pct,
    )

    eth = analyze_asset(
        "ETH",
        eth_prices,
        volume_24h=eth_volume_24h,
        market_cap=eth_market_cap,
        change_24h_pct=eth_change_24h_pct,
    )

    relative_performance = None

    if btc["change_24h_pct"] is not None and eth["change_24h_pct"] is not None:
        relative_performance = (
            eth["change_24h_pct"] - btc["change_24h_pct"]
        )

    return {
        "btc": btc,
        "eth": eth,
        "eth_vs_btc_24h_performance_pct": relative_performance,
    }


__all__ = [
    "moving_average",
    "analyze_asset",
    "analyze_btc_eth",
]

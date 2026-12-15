
from __future__ import annotations

import math
from datetime import datetime, timezone
from typing import Any


ENGINE_VERSION = "1.1.0"


class CycleAnalysisError(ValueError):
    """Raised when cycle analysis receives invalid input."""


def _number(value: Any) -> float | None:
    """Return a finite numeric value or None."""
    if value is None or isinstance(value, bool):
        return None

    try:
        result = float(value)
    except (TypeError, ValueError, OverflowError):
        return None

    return result if math.isfinite(result) else None


def _ratio(
    value: float | None,
    reference: float | None,
) -> float | None:
    if value is None or reference is None or reference <= 0:
        return None
    return value / reference


def _score_level(score: float) -> str:
    if score >= 75:
        return "strong"
    if score >= 60:
        return "moderate"
    if score >= 40:
        return "neutral"
    if score >= 25:
        return "weak"
    return "very_weak"


def _zone_from_ratio(ratio: float | None) -> str:
    if ratio is None:
        return "unknown"
    if ratio <= 0.80:
        return "deep_discount"
    if ratio <= 0.95:
        return "discount"
    if ratio < 1.05:
        return "fair_value"
    if ratio < 1.20:
        return "premium"
    return "extreme_premium"


def analyze_cycle(
    metrics: dict[str, Any],
    cbbi: Any = None,
) -> dict[str, Any]:
    """
    Analyze crypto market cycle using supplied market indicators.

    Supported metrics:
      price, ma20, ma50, ma200, rsi,
      mvrv, nupl, exchange_netflow,
      volume_trend, realized_price,
      timestamp, data_timestamp, data_source, cbbi

    exchange_netflow:
      Positive = net exchange inflow.
      Negative = net exchange outflow.

    volume_trend:
      Positive = increasing volume.
      Negative = decreasing volume.

    CBBI is accepted as an optional externally sourced value.
    This engine does not calculate or fabricate CBBI.
    """
    if not isinstance(metrics, dict):
        raise CycleAnalysisError("metrics must be a dictionary")

    price = _number(metrics.get("price"))
    ma20 = _number(metrics.get("ma20"))
    ma50 = _number(metrics.get("ma50"))
    ma200 = _number(metrics.get("ma200"))
    rsi = _number(metrics.get("rsi"))
    mvrv = _number(metrics.get("mvrv"))
    nupl = _number(metrics.get("nupl", metrics.get("nupL")))
    exchange_netflow = _number(metrics.get("exchange_netflow"))
    volume_trend = _number(metrics.get("volume_trend"))
    realized_price = _number(metrics.get("realized_price"))

    data_timestamp = metrics.get(
        "data_timestamp",
        metrics.get("timestamp"),
    )
    data_source = metrics.get("data_source")

    if price is not None and price <= 0:
        raise CycleAnalysisError("price must be greater than zero")

    if rsi is not None and not 0 <= rsi <= 100:
        raise CycleAnalysisError("rsi must be between 0 and 100")

    if mvrv is not None and mvrv < 0:
        raise CycleAnalysisError("mvrv cannot be negative")

    if nupl is not None and not -1 <= nupl <= 1:
        raise CycleAnalysisError("nupl must be between -1 and 1")

    if any(
        value is not None and value <= 0
        for value in (ma20, ma50, ma200, realized_price)
    ):
        raise CycleAnalysisError(
            "moving averages and realized_price must be positive"
        )

    if cbbi is None:
        cbbi = metrics.get("cbbi")

    cbbi_value = _number(cbbi)

    if cbbi_value is not None and not 0 <= cbbi_value <= 100:
        raise CycleAnalysisError("cbbi must be between 0 and 100")

    evidence: list[str] = []
    warnings: list[str] = []

    # 1. Trend analysis
    bullish_points = 0
    bearish_points = 0

    if price is not None and ma200 is not None:
        if price > ma200:
            bullish_points += 2
            evidence.append("Price is above MA200")
        else:
            bearish_points += 2
            evidence.append("Price is below MA200")

    if ma20 is not None and ma50 is not None:
        if ma20 > ma50:
            bullish_points += 1
            evidence.append("MA20 is above MA50")
        else:
            bearish_points += 1
            evidence.append("MA20 is below MA50")

    if ma50 is not None and ma200 is not None:
        if ma50 > ma200:
            bullish_points += 2
            evidence.append("MA50 is above MA200")
        else:
            bearish_points += 2
            evidence.append("MA50 is below MA200")

    trend_data_available = bool(
        (price is not None and ma200 is not None)
        or (ma20 is not None and ma50 is not None)
        or (ma50 is not None and ma200 is not None)
    )

    if not trend_data_available:
        trend = "unknown"
        warnings.append(
            "Insufficient moving-average data for trend classification"
        )
    elif bullish_points >= bearish_points + 2:
        trend = "bullish"
    elif bearish_points >= bullish_points + 2:
        trend = "bearish"
    else:
        trend = "sideways"

    # 2. Discount / Premium analysis
    ma200_ratio = _ratio(price, ma200)
    realized_ratio = _ratio(price, realized_price)

    ma200_zone = _zone_from_ratio(ma200_ratio)
    realized_zone = _zone_from_ratio(realized_ratio)

    available_ratios = [
        value
        for value in (ma200_ratio, realized_ratio)
        if value is not None
    ]

    if available_ratios:
        average_ratio = sum(available_ratios) / len(available_ratios)
        valuation_zone = _zone_from_ratio(average_ratio)
    else:
        valuation_zone = "unknown"
        warnings.append(
            "Insufficient valuation data for discount/premium analysis"
        )

    # 3. Accumulation / Distribution signals
    accumulation_points = 0
    distribution_points = 0

    if rsi is not None:
        if rsi <= 35:
            accumulation_points += 2
            evidence.append("RSI indicates oversold conditions")
        elif rsi >= 70:
            distribution_points += 2
            evidence.append("RSI indicates overbought conditions")

    if mvrv is not None:
        if mvrv < 1:
            accumulation_points += 2
            evidence.append("MVRV is below 1")
        elif mvrv >= 3:
            distribution_points += 2
            evidence.append("MVRV is elevated")

    if nupl is not None:
        if nupl < 0:
            accumulation_points += 2
            evidence.append(
                "NUPL indicates aggregate unrealized losses"
            )
        elif nupl >= 0.5:
            distribution_points += 2
            evidence.append(
                "NUPL indicates elevated unrealized profits"
            )

    if exchange_netflow is not None:
        if exchange_netflow < 0:
            accumulation_points += 1
            evidence.append("Net exchange outflow detected")
        elif exchange_netflow > 0:
            distribution_points += 1
            evidence.append("Net exchange inflow detected")

    if volume_trend is not None:
        if volume_trend > 0:
            evidence.append("Trading volume is increasing")
        elif volume_trend < 0:
            evidence.append("Trading volume is decreasing")

    if accumulation_points >= distribution_points + 2:
        market_behavior = "accumulation"
    elif distribution_points >= accumulation_points + 2:
        market_behavior = "distribution"
    else:
        market_behavior = "mixed_or_neutral"

    # 4. Failed cycle warning
    failed_cycle_signals = []

    if trend == "bullish" and price is not None and ma50 is not None:
        if price < ma50:
            failed_cycle_signals.append(
                "Bullish trend is weakening: price is below MA50"
            )

    if trend == "bearish" and price is not None and ma50 is not None:
        if price > ma50:
            failed_cycle_signals.append(
                "Bearish trend may be recovering: price is above MA50"
            )

    if (
        ma20 is not None
        and ma50 is not None
        and ma200 is not None
        and ma20 < ma50 < ma200
    ):
        failed_cycle_signals.append(
            "Bearish moving-average alignment detected"
        )

    if (
        ma20 is not None
        and ma50 is not None
        and ma200 is not None
        and ma20 > ma50 > ma200
    ):
        failed_cycle_signals.append(
            "Bullish moving-average alignment detected"
        )

    if failed_cycle_signals:
        warnings.extend(failed_cycle_signals)

    failed_cycle_status = (
        "warning"
        if failed_cycle_signals
        else "no_confirmed_warning"
    )

    # 5. CBBI interpretation
    if cbbi_value is None:
        cbbi_zone = "unavailable"
    elif cbbi_value >= 90:
        cbbi_zone = "extreme_greed"
    elif cbbi_value >= 75:
        cbbi_zone = "high_risk"
    elif cbbi_value >= 50:
        cbbi_zone = "mid_cycle"
    elif cbbi_value >= 25:
        cbbi_zone = "low_to_mid_cycle"
    else:
        cbbi_zone = "low_cycle"

    # 6. Overall cycle classification
    if trend == "bullish" and valuation_zone in (
        "discount",
        "deep_discount",
    ):
        cycle_stage = "bull_market_correction"
    elif trend == "bullish" and valuation_zone in (
        "premium",
        "extreme_premium",
    ):
        cycle_stage = "bull_market_late_stage"
    elif trend == "bullish":
        cycle_stage = "bull_market"
    elif trend == "bearish" and market_behavior == "accumulation":
        cycle_stage = "bear_market_accumulation"
    elif trend == "bearish":
        cycle_stage = "bear_market"
    elif market_behavior == "accumulation":
        cycle_stage = "potential_accumulation"
    elif market_behavior == "distribution":
        cycle_stage = "potential_distribution"
    elif trend == "unknown":
        cycle_stage = "insufficient_data"
    else:
        cycle_stage = "sideways_or_transition"

    # 7. Confidence based on available evidence
    available_indicators = sum(
        value is not None
        for value in (
            price,
            ma20,
            ma50,
            ma200,
            rsi,
            mvrv,
            nupl,
            exchange_netflow,
            volume_trend,
            realized_price,
            cbbi_value,
        )
    )

    confidence = round(
        min(100, available_indicators / 8 * 100),
        1,
    )

    if available_indicators < 4:
        warnings.append(
            "Low data coverage: cycle conclusion is preliminary"
        )

    # Transparent trend score, not a probability.
    total_trend_points = bullish_points + bearish_points

    if total_trend_points:
        trend_score = round(
            bullish_points / total_trend_points * 100,
            1,
        )
    else:
        trend_score = None

    # 8. Result
    return {
        "status": "success",
        "engine_version": ENGINE_VERSION,
        "analyzed_at": datetime.now(timezone.utc).isoformat(),

        "cycle": {
            "stage": cycle_stage,
            "trend": trend,
            "market_behavior": market_behavior,
            "failed_cycle_status": failed_cycle_status,
        },

        "valuation": {
            "zone": valuation_zone,
            "price": price,
            "ma200": ma200,
            "realized_price": realized_price,
            "data_timestamp": data_timestamp,
            "data_source": data_source,
            "price_to_ma200": ma200_ratio,
            "price_to_realized_price": realized_ratio,
            "ma200_zone": ma200_zone,
            "realized_price_zone": realized_zone,
        },

        "indicators": {
            "rsi": rsi,
            "mvrv": mvrv,
            "nupl": nupl,
            "cbbi": cbbi_value,
            "cbbi_zone": cbbi_zone,
            "exchange_netflow": exchange_netflow,
            "volume_trend": volume_trend,
        },

        "scores": {
            "trend_score": trend_score,
            "trend_strength": (
                _score_level(trend_score)
                if trend_score is not None
                else "unknown"
            ),
            "accumulation_points": accumulation_points,
            "distribution_points": distribution_points,
            "confidence": confidence,
        },

        "evidence": evidence,
        "warnings": warnings,

        "data_quality": {
            "available_indicators": available_indicators,
            "total_indicators": 11,
            "coverage_percent": round(
                available_indicators / 11 * 100,
                1,
            ),
            "has_price": price is not None,
            "has_ma200": ma200 is not None,
            "has_realized_price": realized_price is not None,
            "has_data_timestamp": data_timestamp is not None,
            "has_data_source": data_source is not None,
        },

        "limitations": [
            "Cycle classification is an analytical estimate, not a prediction.",
            "Accumulation and distribution signals are not proof of whale activity.",
            "CBBI must come from a verified external data source.",
            "Missing indicators are not treated as zero.",
            "Exchange netflow requires consistent provider units and sign convention.",
            "Valuation zone is based only on the available MA200 and realized price ratios.",
            "Data timestamp is supplied by the caller and is not independently verified by this engine.",
        ],
    }


__all__ = [
    "ENGINE_VERSION",
    "CycleAnalysisError",
    "analyze_cycle",
]

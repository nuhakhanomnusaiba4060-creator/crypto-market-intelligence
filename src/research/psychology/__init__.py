
from __future__ import annotations

import math
from datetime import datetime, timezone
from typing import Any


ENGINE_VERSION = "1.0.0"


class PsychologyAnalysisError(ValueError):
    """Raised when psychological analysis receives invalid input."""


def _number(value: Any) -> float | None:
    if value is None or isinstance(value, bool):
        return None

    try:
        result = float(value)
    except (TypeError, ValueError, OverflowError):
        return None

    return result if math.isfinite(result) else None


def _levels(values: Any, name: str) -> list[float]:
    if values is None:
        return []

    if not isinstance(values, (list, tuple)):
        raise PsychologyAnalysisError(f"{name} must be a list or tuple")

    result = []
    for value in values:
        number = _number(value)
        if number is None or number <= 0:
            raise PsychologyAnalysisError(
                f"{name} must contain only positive finite numbers"
            )
        result.append(number)

    return sorted(set(result))


def _sentiment_label(value: float | None) -> str:
    if value is None:
        return "unavailable"
    if value <= 20:
        return "extreme_fear"
    if value <= 40:
        return "fear"
    if value <= 60:
        return "neutral"
    if value <= 80:
        return "greed"
    return "extreme_greed"


def _nearest_level(
    price: float | None,
    levels: list[float],
    direction: str,
) -> float | None:
    if price is None:
        return None

    if direction == "support":
        candidates = [level for level in levels if level <= price]
        return max(candidates) if candidates else None

    candidates = [level for level in levels if level >= price]
    return min(candidates) if candidates else None


def analyze_psychology(metrics: dict[str, Any]) -> dict[str, Any]:
    """
    Analyze market psychology using externally supplied indicators.

    Supported inputs:
      price
      fear_greed_index: 0-100
      rsi: 0-100
      drawdown_pct: positive drawdown magnitude, e.g. 35 means -35%
      volume_change_pct: percentage change
      volatility_pct: positive volatility percentage
      consecutive_down_days: non-negative integer
      support_levels: list of positive prices
      resistance_levels: list of positive prices
      round_number_step: positive price interval

    Anger, depression and capitulation are heuristic market-stress
    classifications, not directly measurable human emotions.
    """
    if not isinstance(metrics, dict):
        raise PsychologyAnalysisError("metrics must be a dictionary")

    price = _number(metrics.get("price"))
    fear_greed = _number(metrics.get("fear_greed_index"))
    rsi = _number(metrics.get("rsi"))
    drawdown = _number(metrics.get("drawdown_pct"))
    volume_change = _number(metrics.get("volume_change_pct"))
    volatility = _number(metrics.get("volatility_pct"))
    down_days_value = _number(metrics.get("consecutive_down_days"))
    round_step = _number(metrics.get("round_number_step"))

    if price is not None and price <= 0:
        raise PsychologyAnalysisError("price must be greater than zero")

    if fear_greed is not None and not 0 <= fear_greed <= 100:
        raise PsychologyAnalysisError(
            "fear_greed_index must be between 0 and 100"
        )

    if rsi is not None and not 0 <= rsi <= 100:
        raise PsychologyAnalysisError("rsi must be between 0 and 100")

    if drawdown is not None and not 0 <= drawdown <= 100:
        raise PsychologyAnalysisError(
            "drawdown_pct must be between 0 and 100"
        )

    if volatility is not None and volatility < 0:
        raise PsychologyAnalysisError("volatility_pct cannot be negative")

    if down_days_value is not None:
        if (
            down_days_value < 0
            or not down_days_value.is_integer()
        ):
            raise PsychologyAnalysisError(
                "consecutive_down_days must be a non-negative integer"
            )

    if round_step is not None and round_step <= 0:
        raise PsychologyAnalysisError(
            "round_number_step must be greater than zero"
        )

    support_levels = _levels(
        metrics.get("support_levels"), "support_levels"
    )
    resistance_levels = _levels(
        metrics.get("resistance_levels"), "resistance_levels"
    )

    down_days = (
        int(down_days_value)
        if down_days_value is not None else None
    )

    warnings: list[str] = []
    evidence: list[str] = []

    # 1. Fear and Greed
    sentiment = _sentiment_label(fear_greed)

    if fear_greed is not None:
        evidence.append(f"Fear and Greed Index: {fear_greed:g}/100")
    else:
        warnings.append("Fear and Greed Index is unavailable")

    # 2. Psychological price levels
    nearest_support = _nearest_level(
        price, support_levels, "support"
    )
    nearest_resistance = _nearest_level(
        price, resistance_levels, "resistance"
    )

    round_number = None
    if price is not None and round_step is not None:
        round_number = round(price / round_step) * round_step

    support_distance_pct = None
    resistance_distance_pct = None

    if price is not None and nearest_support is not None:
        support_distance_pct = round(
            (price - nearest_support) / price * 100, 3
        )

    if price is not None and nearest_resistance is not None:
        resistance_distance_pct = round(
            (nearest_resistance - price) / price * 100, 3
        )

    if not support_levels and not resistance_levels:
        warnings.append(
            "No supplied support or resistance levels; "
            "technical psychological levels are incomplete"
        )

    # 3. Anger zone: persistent negative market stress proxy
    anger_points = 0

    if fear_greed is not None and fear_greed <= 25:
        anger_points += 2
        evidence.append("Extreme fear supports elevated market stress")

    if drawdown is not None and drawdown >= 30:
        anger_points += 2
        evidence.append("Drawdown is at least 30%")

    if down_days is not None and down_days >= 5:
        anger_points += 1
        evidence.append("Five or more consecutive down days")

    if volume_change is not None and volume_change >= 50:
        anger_points += 1
        evidence.append("Trading volume increased sharply")

    if anger_points >= 4:
        anger_zone = "active"
    elif anger_points >= 2:
        anger_zone = "elevated"
    else:
        anger_zone = "not_detected"

    # 4. Depression zone: prolonged pessimism proxy
    depression_points = 0

    if fear_greed is not None and fear_greed <= 20:
        depression_points += 2

    if drawdown is not None and drawdown >= 50:
        depression_points += 2

    if down_days is not None and down_days >= 10:
        depression_points += 2

    if rsi is not None and rsi <= 30:
        depression_points += 1

    if depression_points >= 5:
        depression_zone = "active"
    elif depression_points >= 3:
        depression_zone = "elevated"
    else:
        depression_zone = "not_detected"

    # 5. Capitulation: sharp selling stress proxy
    capitulation_points = 0

    if drawdown is not None and drawdown >= 20:
        capitulation_points += 1

    if fear_greed is not None and fear_greed <= 15:
        capitulation_points += 1

    if rsi is not None and rsi <= 25:
        capitulation_points += 1

    if volume_change is not None and volume_change >= 100:
        capitulation_points += 1

    if volatility is not None and volatility >= 8:
        capitulation_points += 1

    if capitulation_points >= 4:
        capitulation = "strong_signal"
    elif capitulation_points >= 3:
        capitulation = "possible_signal"
    else:
        capitulation = "not_detected"

    if capitulation != "not_detected":
        warnings.append(
            "Capitulation signal is heuristic; it does not confirm "
            "a market bottom"
        )

    # 6. Overall psychological state
    if capitulation == "strong_signal":
        overall_state = "capitulation_risk"
    elif depression_zone == "active":
        overall_state = "deep_market_pessimism"
    elif anger_zone == "active":
        overall_state = "high_market_frustration"
    elif sentiment == "extreme_fear":
        overall_state = "extreme_fear"
    elif sentiment == "fear":
        overall_state = "fear"
    elif sentiment == "extreme_greed":
        overall_state = "extreme_greed"
    elif sentiment == "greed":
        overall_state = "greed"
    elif sentiment == "unavailable":
        overall_state = "insufficient_data"
    else:
        overall_state = "neutral_or_mixed"

    # 7. Data coverage and confidence
    available_indicators = sum(
        value is not None
        for value in (
            price,
            fear_greed,
            rsi,
            drawdown,
            volume_change,
            volatility,
            down_days_value,
        )
    )

    confidence = round(available_indicators / 7 * 100, 1)

    if available_indicators < 4:
        warnings.append(
            "Low data coverage: psychological assessment is preliminary"
        )

    return {
        "status": "success",
        "engine_version": ENGINE_VERSION,
        "analyzed_at": datetime.now(timezone.utc).isoformat(),
        "overall_state": overall_state,
        "sentiment": {
            "fear_greed_index": fear_greed,
            "classification": sentiment,
        },
        "psychological_levels": {
            "price": price,
            "nearest_support": nearest_support,
            "nearest_resistance": nearest_resistance,
            "round_number": round_number,
            "support_distance_pct": support_distance_pct,
            "resistance_distance_pct": resistance_distance_pct,
        },
        "stress_zones": {
            "anger_zone": anger_zone,
            "anger_points": anger_points,
            "depression_zone": depression_zone,
            "depression_points": depression_points,
            "capitulation": capitulation,
            "capitulation_points": capitulation_points,
        },
        "indicators": {
            "rsi": rsi,
            "drawdown_pct": drawdown,
            "volume_change_pct": volume_change,
            "volatility_pct": volatility,
            "consecutive_down_days": down_days,
        },
        "data_quality": {
            "available_indicators": available_indicators,
            "total_indicators": 7,
            "coverage_percent": round(
                available_indicators / 7 * 100, 1
            ),
            "confidence": confidence,
        },
        "evidence": evidence,
        "warnings": warnings,
        "limitations": [
            "Market psychology is inferred from observable market indicators.",
            "Anger and depression are heuristic market-stress labels, not measured human emotions.",
            "Capitulation does not confirm that a market bottom has formed.",
            "Support and resistance levels must be supplied by a verified source.",
            "Fear and Greed Index must be supplied by a verified data provider.",
            "Missing indicators are not treated as zero.",
        ],
    }


__all__ = [
    "ENGINE_VERSION",
    "PsychologyAnalysisError",
    "analyze_psychology",
]

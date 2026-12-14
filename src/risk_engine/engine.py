
"""Market-wide risk assessment engine.

Risk scores use a 0-100 scale:
0 = lowest risk, 100 = highest risk.
Only supplied, valid scores are included. Missing modules are never treated as zero.
"""

from __future__ import annotations

from datetime import datetime, timezone
from math import isfinite
from typing import Any, Mapping


EXPECTED_MODULES = (
    "market_overview",
    "stablecoin_intelligence",
    "btc_eth",
    "defi",
    "exchange_liquidity",
    "macro_economy",
    "etf_institutional",
    "regulation_global_risk",
    "pqc_quantum",
    "trm_crypto_crime",
    "crypto_cycle_zone",
    "psychological_intelligence",
    "news_intelligence",
    "market_risk",
    "final_market_decision",
    "historical_reports",
)


def _valid_score(value: Any) -> float | None:
    """Extract a valid risk score from a number or result dictionary."""
    if isinstance(value, Mapping):
        value = value.get("risk_score")

    if isinstance(value, bool):
        return None

    try:
        score = float(value)
    except (TypeError, ValueError):
        return None

    if not isfinite(score) or not 0 <= score <= 100:
        return None

    return score


def assess_market_risk(
    module_scores: Mapping[str, Any],
    *,
    critical_flags: list[Mapping[str, Any]] | None = None,
    minimum_modules: int = 3,
    minimum_coverage: float = 50.0,
) -> dict[str, Any]:
    """Calculate a transparent market-wide risk assessment.

    A critical flag affects the result only when its ``confirmed`` field is True.
    """
    if not isinstance(module_scores, Mapping):
        raise TypeError("module_scores must be a mapping")

    if minimum_modules < 1:
        raise ValueError("minimum_modules must be at least 1")

    if not 0 <= minimum_coverage <= 100:
        raise ValueError("minimum_coverage must be between 0 and 100")

    valid_scores: dict[str, float] = {}
    invalid_modules: list[str] = []

    for name, raw_value in module_scores.items():
        if name not in EXPECTED_MODULES:
            continue

        score = _valid_score(raw_value)
        if score is None:
            invalid_modules.append(name)
        else:
            valid_scores[name] = score

    missing_modules = [
        name for name in EXPECTED_MODULES if name not in valid_scores
    ]

    coverage = len(valid_scores) / len(EXPECTED_MODULES) * 100
    enough_data = (
        len(valid_scores) >= minimum_modules
        and coverage >= minimum_coverage
    )

    confirmed_flags = [
        dict(flag)
        for flag in (critical_flags or [])
        if isinstance(flag, Mapping) and flag.get("confirmed") is True
    ]

    average_score = (
        round(sum(valid_scores.values()) / len(valid_scores), 2)
        if valid_scores
        else None
    )

    if confirmed_flags:
        risk_level = "CRITICAL"
    elif not enough_data:
        risk_level = "INSUFFICIENT_DATA"
    elif average_score >= 75:
        risk_level = "CRITICAL"
    elif average_score >= 60:
        risk_level = "HIGH"
    elif average_score >= 40:
        risk_level = "MODERATE"
    else:
        risk_level = "LOW"

    return {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "risk_score": average_score,
        "risk_level": risk_level,
        "data_sufficient": enough_data,
        "module_count": len(valid_scores),
        "expected_module_count": len(EXPECTED_MODULES),
        "coverage_percent": round(coverage, 2),
        "module_scores": valid_scores,
        "missing_modules": missing_modules,
        "invalid_modules": invalid_modules,
        "confirmed_critical_flags": confirmed_flags,
    }

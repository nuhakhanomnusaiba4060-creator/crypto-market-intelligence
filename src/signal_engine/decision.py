
"""Final market decision engine.

This is a market-level decision, not an asset-specific trading signal.
It never generates BUY from market risk alone.
"""

from __future__ import annotations

from typing import Any, Mapping


VALID_RISK_LEVELS = {
    "LOW",
    "MODERATE",
    "HIGH",
    "CRITICAL",
    "INSUFFICIENT_DATA",
}


def make_final_decision(
    risk_assessment: Mapping[str, Any],
) -> dict[str, Any]:
    """Convert a risk assessment into a conservative market decision."""
    if not isinstance(risk_assessment, Mapping):
        raise TypeError("risk_assessment must be a mapping")

    risk_level = risk_assessment.get("risk_level")
    risk_score = risk_assessment.get("risk_score")
    data_sufficient = risk_assessment.get("data_sufficient") is True
    critical_flags = risk_assessment.get("confirmed_critical_flags") or []

    if risk_level not in VALID_RISK_LEVELS:
        raise ValueError("Invalid risk_level in risk assessment")

    if risk_score is not None:
        try:
            risk_score = float(risk_score)
        except (TypeError, ValueError):
            raise ValueError("risk_score must be a number or None")

        if not 0 <= risk_score <= 100:
            raise ValueError("risk_score must be between 0 and 100")

    if critical_flags:
        decision = "SELL"
        reason = "এক বা একাধিক নিশ্চিত Critical Risk পাওয়া গেছে।"
    elif not data_sufficient or risk_score is None:
        decision = "WAIT"
        reason = "পর্যাপ্ত যাচাই করা বাজার-তথ্য পাওয়া যায়নি।"
    elif risk_level == "CRITICAL" or risk_score >= 75:
        decision = "SELL"
        reason = "বাজারের ঝুঁকি অত্যন্ত বেশি।"
    elif risk_level == "HIGH" or risk_score >= 60:
        decision = "WAIT"
        reason = "বাজারের ঝুঁকি বেশি; নতুন সিদ্ধান্তের আগে অপেক্ষা করুন।"
    elif risk_level == "MODERATE" or risk_score >= 40:
        decision = "HOLD"
        reason = "বাজারে মাঝারি ঝুঁকি রয়েছে; নতুন BUY সিগন্যাল দেওয়া হচ্ছে না।"
    else:
        decision = "HOLD"
        reason = (
            "বাজারের সামগ্রিক ঝুঁকি কম, তবে এটি একা কোনো কয়েনের BUY "
            "সিদ্ধান্তের জন্য যথেষ্ট নয়।"
        )

    return {
        "decision": decision,
        "reason": reason,
        "risk_level": risk_level,
        "risk_score": risk_score,
        "data_sufficient": data_sufficient,
        "timestamp": risk_assessment.get("timestamp"),
        "is_asset_specific": False,
    }


def analyze_market(
    module_scores: Mapping[str, Any],
    *,
    critical_flags: list[Mapping[str, Any]] | None = None,
) -> dict[str, Any]:
    """Run risk assessment and final market decision together."""
    from src.risk_engine.engine import assess_market_risk

    risk = assess_market_risk(
        module_scores,
        critical_flags=critical_flags,
    )

    decision = make_final_decision(risk)

    return {
        "risk_assessment": risk,
        "final_decision": decision,
    }

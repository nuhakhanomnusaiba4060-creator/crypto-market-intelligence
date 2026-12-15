
"""Final market decision engine.

This is a market-level decision, not an asset-specific trading signal.
It never generates BUY from market risk alone.

Cycle analysis is included as supporting market context.
It does not independently change the final market decision.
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


def _extract_cycle_context(
    cycle_analysis: Mapping[str, Any] | None,
) -> dict[str, Any] | None:
    """Extract relevant cycle and valuation information safely."""
    if cycle_analysis is None:
        return None

    if not isinstance(cycle_analysis, Mapping):
        raise TypeError("cycle_analysis must be a mapping or None")

    cycle = cycle_analysis.get("cycle")
    valuation = cycle_analysis.get("valuation")
    scores = cycle_analysis.get("scores")
    data_quality = cycle_analysis.get("data_quality")

    return {
        "status": cycle_analysis.get("status"),
        "engine_version": cycle_analysis.get("engine_version"),
        "analyzed_at": cycle_analysis.get("analyzed_at"),
        "cycle": (
            dict(cycle)
            if isinstance(cycle, Mapping)
            else None
        ),
        "valuation": (
            dict(valuation)
            if isinstance(valuation, Mapping)
            else None
        ),
        "scores": (
            dict(scores)
            if isinstance(scores, Mapping)
            else None
        ),
        "data_quality": (
            dict(data_quality)
            if isinstance(data_quality, Mapping)
            else None
        ),
        "warnings": list(cycle_analysis.get("warnings") or []),
    }


def make_final_decision(
    risk_assessment: Mapping[str, Any],
    *,
    cycle_analysis: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Convert risk assessment into a conservative market decision.

    Cycle analysis is attached as context only.
    It does not override the risk-based decision.
    """
    if not isinstance(risk_assessment, Mapping):
        raise TypeError("risk_assessment must be a mapping")

    risk_level = risk_assessment.get("risk_level")
    risk_score = risk_assessment.get("risk_score")
    data_sufficient = risk_assessment.get("data_sufficient") is True
    critical_flags = risk_assessment.get("confirmed_critical_flags") or []

    if risk_level not in VALID_RISK_LEVELS:
        raise ValueError("Invalid risk_level in risk assessment")

    if risk_score is not None:
        if isinstance(risk_score, bool):
            raise ValueError("risk_score must be a number or None")

        try:
            risk_score = float(risk_score)
        except (TypeError, ValueError, OverflowError):
            raise ValueError("risk_score must be a number or None")

        if not 0 <= risk_score <= 100:
            raise ValueError("risk_score must be between 0 and 100")

    cycle_context = _extract_cycle_context(cycle_analysis)

    if critical_flags:
        decision = "SELL"
        reason = "এক বা একাধিক নিশ্চিত Critical Risk পাওয়া গেছে."

    elif not data_sufficient or risk_score is None:
        decision = "WAIT"
        reason = "পর্যাপ্ত যাচাই করা বাজার-তথ্য পাওয়া যায়নি."

    elif risk_level == "CRITICAL" or risk_score >= 75:
        decision = "SELL"
        reason = "বাজারের ঝুঁকি অত্যন্ত বেশি."

    elif risk_level == "HIGH" or risk_score >= 60:
        decision = "WAIT"
        reason = "বাজারের ঝুঁকি বেশি; নতুন সিদ্ধান্তের আগে অপেক্ষা করুন."

    elif risk_level == "MODERATE" or risk_score >= 40:
        decision = "HOLD"
        reason = (
            "বাজারে মাঝারি ঝুঁকি রয়েছে; "
            "নতুন BUY সিগন্যাল দেওয়া হচ্ছে না."
        )

    else:
        decision = "HOLD"
        reason = (
            "বাজারের সামগ্রিক ঝুঁকি কম, তবে এটি একা কোনো কয়েনের BUY "
            "সিদ্ধান্তের জন্য যথেষ্ট নয়."
        )

    valuation = (
        cycle_context.get("valuation")
        if cycle_context is not None
        else None
    )

    return {
        "decision": decision,
        "reason": reason,
        "risk_level": risk_level,
        "risk_score": risk_score,
        "data_sufficient": data_sufficient,
        "timestamp": risk_assessment.get("timestamp"),
        "is_asset_specific": False,

        # Supporting cycle context; does not control the decision.
        "cycle_analysis": cycle_context,
        "cycle_valuation": valuation,
    }


def analyze_market(
    module_scores: Mapping[str, Any],
    *,
    critical_flags: list[Mapping[str, Any]] | None = None,
    cycle_analysis: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Run market risk assessment and final decision together."""
    if not isinstance(module_scores, Mapping):
        raise TypeError("module_scores must be a mapping")

    if cycle_analysis is not None and not isinstance(
        cycle_analysis,
        Mapping,
    ):
        raise TypeError("cycle_analysis must be a mapping or None")

    from src.risk_engine.engine import assess_market_risk

    risk = assess_market_risk(
        module_scores,
        critical_flags=critical_flags,
    )

    decision = make_final_decision(
        risk,
        cycle_analysis=cycle_analysis,
    )

    return {
        "risk_assessment": risk,
        "final_decision": decision,
        "cycle_analysis": (
            _extract_cycle_context(cycle_analysis)
            if cycle_analysis is not None
            else None
        ),
    }


__all__ = [
    "VALID_RISK_LEVELS",
    "make_final_decision",
    "analyze_market",
]

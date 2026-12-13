
"""Evidence-based reliability scoring for crypto news."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from typing import Any

SOURCE_IDENTITY_WEIGHT = 30.0
PRIMARY_EVIDENCE_WEIGHT = 25.0
INDEPENDENT_CONFIRMATION_WEIGHT = 25.0
HISTORICAL_ACCURACY_WEIGHT = 20.0

MIN_HISTORICAL_SAMPLE_SIZE = 10
MIN_EVIDENCE_COVERAGE_FOR_FINAL_STATUS = 70.0


@dataclass(frozen=True)
class ReliabilityEvidence:
    """Explicit evidence supplied to the reliability evaluator.

    None means the evidence has not been verified.
    False or zero means it was checked and not found.
    """

    source_identified: bool | None = None
    primary_source_verified: bool | None = None
    independent_confirmations: int | None = None
    historical_accuracy: float | None = None
    historical_sample_size: int = 0
    anonymous_source: bool = False


@dataclass(frozen=True)
class ReliabilityResult:
    status: str
    score: float | None
    evidence_coverage: float
    source_identity_score: float | None
    primary_evidence_score: float | None
    confirmation_score: float | None
    historical_accuracy_score: float | None
    independent_confirmations: int | None
    historical_sample_size: int
    evaluated_at: str
    reasons: tuple[str, ...]

    def to_payload(self) -> dict[str, Any]:
        """Return JSON-compatible result."""
        payload = asdict(self)
        payload["reasons"] = list(self.reasons)
        return payload


def _utc_now(value: datetime | None) -> datetime:
    current = value or datetime.now(timezone.utc)
    if current.tzinfo is None or current.utcoffset() is None:
        return current.replace(tzinfo=timezone.utc)
    return current.astimezone(timezone.utc)


def _confirmation_points(count: int) -> float:
    if count < 0:
        raise ValueError("Independent confirmation count cannot be negative.")
    if count == 0:
        return 0.0
    if count == 1:
        return 12.5
    if count == 2:
        return 20.0
    return 25.0


def calculate_reliability(
    evidence: ReliabilityEvidence,
    evaluated_at: datetime | None = None,
) -> ReliabilityResult:
    """Calculate a reliability score without inventing missing evidence."""

    now_text = _utc_now(evaluated_at).isoformat()
    reasons: list[str] = []

    earned = 0.0
    covered_weight = 0.0

    source_score = None
    primary_score = None
    confirmation_score = None
    historical_score = None

    if evidence.anonymous_source:
        source_score = 0.0
        covered_weight += SOURCE_IDENTITY_WEIGHT
        reasons.append("Anonymous source: identity is not independently verifiable.")
    elif evidence.source_identified is not None:
        covered_weight += SOURCE_IDENTITY_WEIGHT
        source_score = (
            SOURCE_IDENTITY_WEIGHT if evidence.source_identified else 0.0
        )
        if evidence.source_identified:
            earned += source_score
            reasons.append("Publisher identity is identified.")
        else:
            reasons.append("Publisher identity could not be verified.")
    else:
        reasons.append("Source identity evidence is missing.")

    if evidence.primary_source_verified is not None:
        covered_weight += PRIMARY_EVIDENCE_WEIGHT
        primary_score = (
            PRIMARY_EVIDENCE_WEIGHT
            if evidence.primary_source_verified
            else 0.0
        )
        earned += primary_score
        if evidence.primary_source_verified:
            reasons.append("A relevant primary or official source was verified.")
        else:
            reasons.append("No verified primary-source evidence was supplied.")
    else:
        reasons.append("Primary-source verification is missing.")

    if evidence.independent_confirmations is not None:
        confirmation_score = _confirmation_points(
            evidence.independent_confirmations
        )
        covered_weight += INDEPENDENT_CONFIRMATION_WEIGHT
        earned += confirmation_score
        reasons.append(
            "Independent confirmations checked: "
            f"{evidence.independent_confirmations}."
        )
    else:
        reasons.append("Independent confirmation count is missing.")

    sample_size = evidence.historical_sample_size
    if sample_size < 0:
        raise ValueError("Historical sample size cannot be negative.")

    if evidence.historical_accuracy is not None:
        accuracy = evidence.historical_accuracy
        if not 0.0 <= accuracy <= 1.0:
            raise ValueError("Historical accuracy must be between 0 and 1.")
        if sample_size < MIN_HISTORICAL_SAMPLE_SIZE:
            reasons.append(
                "Historical accuracy excluded: at least "
                f"{MIN_HISTORICAL_SAMPLE_SIZE} verified records are required."
            )
        else:
            covered_weight += HISTORICAL_ACCURACY_WEIGHT
            historical_score = round(
                HISTORICAL_ACCURACY_WEIGHT * accuracy, 2
            )
            earned += historical_score
            reasons.append(
                f"Historical accuracy uses {sample_size} verified records."
            )
    else:
        reasons.append("Historical accuracy evidence is missing.")

    coverage = round(covered_weight, 2)

    if coverage == 0:
        status = "UNKNOWN"
        score = None
        reasons.append("No usable reliability evidence is available.")
    else:
        score = round(min(earned, 100.0), 2)

        if coverage < MIN_EVIDENCE_COVERAGE_FOR_FINAL_STATUS:
            status = "PROVISIONAL"
            reasons.append("Evidence coverage is insufficient for a final rating.")
        elif score >= 80:
            status = "VERIFIED"
        elif score >= 60:
            status = "MODERATE"
        else:
            status = "LOW"

    return ReliabilityResult(
        status=status,
        score=score,
        evidence_coverage=coverage,
        source_identity_score=source_score,
        primary_evidence_score=primary_score,
        confirmation_score=confirmation_score,
        historical_accuracy_score=historical_score,
        independent_confirmations=evidence.independent_confirmations,
        historical_sample_size=sample_size,
        evaluated_at=now_text,
        reasons=tuple(reasons),
    )


def article_reliability_payload(
    evidence: ReliabilityEvidence,
    evaluated_at: datetime | None = None,
) -> dict[str, Any]:
    """Build reliability fields for an article's database JSON payload."""
    result = calculate_reliability(evidence, evaluated_at)
    return {"reliability": result.to_payload()}

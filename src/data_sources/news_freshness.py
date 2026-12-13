
"""Evidence-based freshness scoring for collected crypto news articles."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from typing import Any

HALF_LIFE_HOURS = 48.0
MAX_FRESHNESS_SCORE = 100.0

BREAKING_MAX_HOURS = 6.0
FRESH_MAX_HOURS = 24.0
RECENT_MAX_HOURS = 72.0
AGING_MAX_HOURS = 168.0


@dataclass(frozen=True)
class FreshnessResult:
    """Freshness assessment for one news article."""

    status: str
    score: float | None
    age_hours: float | None
    published_at: str | None
    evaluated_at: str
    half_life_hours: float = HALF_LIFE_HOURS

    def to_payload(self) -> dict[str, Any]:
        """Return a JSON-compatible representation."""
        return asdict(self)


def _as_utc(value: datetime) -> datetime:
    """Normalize a datetime to UTC.

    Naive datetimes are treated as UTC because project timestamps
    are stored internally in UTC.
    """
    if value.tzinfo is None or value.utcoffset() is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def _isoformat(value: datetime) -> str:
    return _as_utc(value).isoformat()


def _classify_age(age_hours: float) -> str:
    if age_hours <= BREAKING_MAX_HOURS:
        return "BREAKING"
    if age_hours <= FRESH_MAX_HOURS:
        return "FRESH"
    if age_hours <= RECENT_MAX_HOURS:
        return "RECENT"
    if age_hours <= AGING_MAX_HOURS:
        return "AGING"
    return "STALE"


def calculate_freshness(
    published_at: datetime | None,
    evaluated_at: datetime | None = None,
) -> FreshnessResult:
    """Calculate news freshness using a 48-hour exponential half-life.

    Missing publication timestamps are UNKNOWN.
    Future publication timestamps are INVALID_TIMESTAMP.
    Neither case receives a numeric score.
    """
    now = _as_utc(evaluated_at or datetime.now(timezone.utc))
    now_text = now.isoformat()

    if published_at is None:
        return FreshnessResult(
            status="UNKNOWN",
            score=None,
            age_hours=None,
            published_at=None,
            evaluated_at=now_text,
        )

    published = _as_utc(published_at)

    if published > now:
        return FreshnessResult(
            status="INVALID_TIMESTAMP",
            score=None,
            age_hours=None,
            published_at=published.isoformat(),
            evaluated_at=now_text,
        )

    age_hours = (now - published).total_seconds() / 3600.0

    # Exponential decay: score halves every 48 hours.
    score = MAX_FRESHNESS_SCORE * (
        0.5 ** (age_hours / HALF_LIFE_HOURS)
    )

    return FreshnessResult(
        status=_classify_age(age_hours),
        score=round(score, 2),
        age_hours=round(age_hours, 2),
        published_at=published.isoformat(),
        evaluated_at=now_text,
    )


def article_freshness_payload(
    article: Any,
    evaluated_at: datetime | None = None,
) -> dict[str, Any]:
    """Build freshness fields for an article's database JSON payload."""
    result = calculate_freshness(
        published_at=getattr(article, "published_at", None),
        evaluated_at=evaluated_at,
    )
    return {
        "freshness": result.to_payload(),
    }

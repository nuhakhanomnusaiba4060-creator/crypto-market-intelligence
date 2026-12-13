
"""Evidence-based market impact classification for crypto news."""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass
from typing import Any


TOPIC_KEYWORDS = {
    "BTC": ("bitcoin", "btc"),
    "ETH": ("ethereum", "ether", "eth"),
    "DEFI": ("defi", "tvl", "dex", "lending protocol"),
    "STABLECOIN": ("stablecoin", "usdt", "usdc", "depeg"),
    "EXCHANGE": ("exchange", "binance", "coinbase", "kraken"),
    "REGULATION": ("regulation", "sec", "cftc", "ban", "legislation"),
    "SECURITY": ("hack", "exploit", "breach", "vulnerability", "security"),
    "MACRO": ("federal reserve", "fed", "inflation", "interest rate", "dxy"),
}


@dataclass(frozen=True)
class NewsImpactResult:
    status: str
    score: int | None
    topics: tuple[str, ...]
    evidence_verified: bool
    reason: str

    def to_payload(self) -> dict[str, Any]:
        result = asdict(self)
        result["topics"] = list(self.topics)
        return result


def detect_topics(text: str) -> tuple[str, ...]:
    """Detect topic labels; this does not determine market direction."""
    normalized = re.sub(r"[^a-z0-9 ]+", " ", text.casefold())
    normalized = f" {normalized} "

    found = []
    for topic, keywords in TOPIC_KEYWORDS.items():
        if any(
            re.search(
                r"(?<![a-z0-9])" + re.escape(keyword) + r"(?![a-z0-9])",
                normalized,
            )
            for keyword in keywords
        ):
            found.append(topic)

    return tuple(found)


def classify_impact(
    text: str,
    direction: int | None = None,
    magnitude: int | None = None,
    evidence_verified: bool = False,
) -> NewsImpactResult:
    """Classify impact only when verified direction and magnitude are supplied.

    direction: -1 negative, 0 neutral, 1 positive.
    magnitude: integer from 0 to 100.
    """

    if not isinstance(text, str):
        raise TypeError("text must be a string.")

    if not isinstance(evidence_verified, bool):
        raise ValueError("evidence_verified must be a boolean.")

    topics = detect_topics(text)

    if direction is None or magnitude is None or not evidence_verified:
        return NewsImpactResult(
            status="UNKNOWN",
            score=None,
            topics=topics,
            evidence_verified=evidence_verified,
            reason="Verified impact direction and magnitude are required.",
        )

    if isinstance(direction, bool) or direction not in (-1, 0, 1):
        raise ValueError("direction must be -1, 0 or 1.")

    if isinstance(magnitude, bool) or not isinstance(magnitude, int):
        raise ValueError("magnitude must be an integer.")

    if not 0 <= magnitude <= 100:
        raise ValueError("magnitude must be between 0 and 100.")

    if direction == 0:
        if magnitude != 0:
            raise ValueError("Neutral impact must have magnitude 0.")
        score = 0
    else:
        if magnitude == 0:
            raise ValueError("Positive or negative impact needs magnitude above 0.")
        score = direction * magnitude

    if score >= 80:
        status = "HIGH_POSITIVE"
    elif score >= 50:
        status = "MEDIUM_POSITIVE"
    elif score > 0:
        status = "LOW_POSITIVE"
    elif score == 0:
        status = "NEUTRAL"
    elif score <= -80:
        status = "HIGH_NEGATIVE"
    elif score <= -50:
        status = "MEDIUM_NEGATIVE"
    else:
        status = "LOW_NEGATIVE"

    return NewsImpactResult(
        status=status,
        score=score,
        topics=topics,
        evidence_verified=True,
        reason="Impact classified from verified evidence inputs.",
    )


def article_impact_payload(
    text: str,
    direction: int | None = None,
    magnitude: int | None = None,
    evidence_verified: bool = False,
) -> dict[str, Any]:
    """Build a JSON-compatible payload for news_articles.payload."""
    result = classify_impact(
        text=text,
        direction=direction,
        magnitude=magnitude,
        evidence_verified=evidence_verified,
    )
    return {"impact": result.to_payload()}

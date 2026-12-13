
"""Integrate news freshness, reliability and cross-source verification."""

from __future__ import annotations

from datetime import datetime
from typing import Sequence

from sqlalchemy.orm import Session

from src.data_sources.news_cross_verification import (
    NewsReference,
    verify_cross_source,
)
from src.data_sources.news_freshness import calculate_freshness
from src.data_sources.news_reliability import (
    ReliabilityEvidence,
    calculate_reliability,
)
from src.database.models import NewsArticle


def evaluate_news_article(
    session: Session,
    article_id: int,
    reference: NewsReference,
    evidence: ReliabilityEvidence,
    candidates: Sequence[NewsReference] = (),
    evaluated_at: datetime | None = None,
) -> dict:
    """Evaluate and persist all news intelligence scores for one article.

    The caller supplies verified publisher and evidence information.
    Existing payload fields are preserved.
    """

    try:
        article = session.get(NewsArticle, article_id)

        if article is None:
            raise ValueError(f"News article {article_id} was not found.")

        if reference.title.strip() != article.title.strip():
            raise ValueError("Reference title does not match database article.")

        freshness = calculate_freshness(
            published_at=article.published_at,
            evaluated_at=evaluated_at,
        )

        reliability = calculate_reliability(
            evidence=evidence,
            evaluated_at=evaluated_at,
        )

        cross_source = verify_cross_source(
            article=reference,
            candidates=list(candidates),
        )

        payload = dict(article.payload or {})
        payload.update({
            "freshness": freshness.to_payload(),
            "reliability": reliability.to_payload(),
            "cross_source_verification": cross_source.to_payload(),
        })

        article.payload = payload
        article.reliability_score = reliability.score

        session.commit()

        return {
            "article_id": article.id,
            "freshness": freshness.to_payload(),
            "reliability": reliability.to_payload(),
            "cross_source_verification": cross_source.to_payload(),
        }

    except Exception:
        session.rollback()
        raise

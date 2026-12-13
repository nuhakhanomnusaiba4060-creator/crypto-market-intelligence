
from datetime import datetime, timezone

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from src.database.base import Base
from src.database.models import NewsArticle
from src.data_sources.news_cross_verification import NewsReference
from src.data_sources.news_reliability import ReliabilityEvidence
from src.data_sources.news_intelligence import evaluate_news_article


@pytest.fixture
def session():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    factory = sessionmaker(
        bind=engine,
        expire_on_commit=False,
    )
    db = factory()
    try:
        yield db
    finally:
        db.close()
        engine.dispose()


def test_news_intelligence_persists_all_scores(session):
    article = NewsArticle(
        title="Bitcoin ETF market update",
        category="crypto_news",
        published_at=datetime(2026, 12, 13, 10, tzinfo=timezone.utc),
        payload={"existing_field": "preserved"},
    )
    session.add(article)
    session.commit()

    reference = NewsReference(
        source="CoinDesk",
        publisher_group="group_a",
        title=article.title,
    )
    evidence = ReliabilityEvidence(
        source_identified=True,
        primary_source_verified=True,
        independent_confirmations=2,
    )
    candidates = [
        NewsReference(
            source="Decrypt",
            publisher_group="group_b",
            title=article.title,
        )
    ]

    result = evaluate_news_article(
        session=session,
        article_id=article.id,
        reference=reference,
        evidence=evidence,
        candidates=candidates,
        evaluated_at=datetime(
            2026, 12, 13, 12, tzinfo=timezone.utc
        ),
    )

    session.refresh(article)

    assert result["freshness"]["score"] is not None
    assert result["reliability"]["score"] == 75.0
    assert result["cross_source_verification"]["status"] == "CONFIRMED"

    assert article.payload["existing_field"] == "preserved"
    assert "freshness" in article.payload
    assert "reliability" in article.payload
    assert "cross_source_verification" in article.payload
    assert float(article.reliability_score) == 75.0


def test_missing_article_is_rejected(session):
    reference = NewsReference(
        source="CoinDesk",
        publisher_group="group_a",
        title="Missing article",
    )

    with pytest.raises(ValueError):
        evaluate_news_article(
            session=session,
            article_id=999,
            reference=reference,
            evidence=ReliabilityEvidence(),
        )

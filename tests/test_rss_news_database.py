
from datetime import datetime, timezone

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from src.database.base import Base
from src.database.models import DataSource, NewsArticle as DBNewsArticle
from src.data_sources.rss_news_collector import (
    CollectionReport,
    NewsArticle,
    SourceCollectionResult,
)
from src.data_sources.rss_news_database import (
    persist_collection_report,
)


@pytest.fixture
def session():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)

    factory = sessionmaker(
        bind=engine,
        autoflush=False,
        expire_on_commit=False,
    )

    db = factory()

    try:
        yield db
    finally:
        db.close()
        engine.dispose()


def make_article(
    source="CoinDesk",
    article_id="article-001",
    title="Bitcoin market update",
    url="https://example.com/bitcoin",
    canonical_url="https://example.com/bitcoin",
    normalized_title="bitcoin market update",
):
    now = datetime(2026, 1, 1, tzinfo=timezone.utc)

    return NewsArticle(
        article_id=article_id,
        source=source,
        title=title,
        url=url,
        canonical_url=canonical_url,
        normalized_title=normalized_title,
        published_at=now,
        collected_at=now,
        summary="Test summary",
        content="Test article content",
    )


def make_report(articles, failed_sources=()):
    results = []

    for source in ("CoinDesk", "Cointelegraph"):
        failed = source in failed_sources

        results.append(
            SourceCollectionResult(
                source=source,
                articles=(),
                success=not failed,
                error="Temporary feed error" if failed else None,
            )
        )

    return CollectionReport(
        articles=tuple(articles),
        source_results=tuple(results),
        collected_count=len(articles),
        duplicate_count=0,
        failed_sources=tuple(failed_sources),
    )


def test_persists_article_and_source(session):
    report = make_report([
        make_article(),
    ])

    result = persist_collection_report(
        session,
        report,
    )

    assert result.status == "SUCCESS"
    assert result.saved_articles == 1
    assert result.duplicate_articles == 0

    article = session.scalars(
        select(DBNewsArticle)
    ).one()

    source = session.scalars(
        select(DataSource).where(
            DataSource.source_key == "rss:coindesk"
        )
    ).one()

    assert article.source_id == source.id
    assert article.external_id == "article-001"
    assert article.title == "Bitcoin market update"
    assert article.url == "https://example.com/bitcoin"
    assert article.category == "crypto_news"
    assert article.payload["normalized_title"] == (
        "bitcoin market update"
    )
    assert article.payload["canonical_url"] == (
        "https://example.com/bitcoin"
    )
    assert article.reliability_score is None
    assert article.impact_score is None


def test_persistent_duplicate_by_canonical_url(session):
    first_report = make_report([
        make_article(),
    ])

    second_report = make_report([
        make_article(
            source="Cointelegraph",
            article_id="article-002",
            title="Different headline",
            url="https://example.com/bitcoin?utm_source=test",
            canonical_url="https://example.com/bitcoin",
            normalized_title="different headline",
        ),
    ])

    first = persist_collection_report(
        session,
        first_report,
    )

    second = persist_collection_report(
        session,
        second_report,
    )

    articles = session.scalars(
        select(DBNewsArticle)
    ).all()

    assert first.saved_articles == 1
    assert second.saved_articles == 0
    assert second.duplicate_articles == 1
    assert len(articles) == 1


def test_persistent_duplicate_by_normalized_title(session):
    first_report = make_report([
        make_article(),
    ])

    second_report = make_report([
        make_article(
            source="Cointelegraph",
            article_id="article-003",
            title="Bitcoin market update!",
            url="https://another-example.com/news",
            canonical_url="https://another-example.com/news",
            normalized_title="bitcoin market update",
        ),
    ])

    persist_collection_report(
        session,
        first_report,
    )

    result = persist_collection_report(
        session,
        second_report,
    )

    assert result.saved_articles == 0
    assert result.duplicate_articles == 1
    assert session.query(DBNewsArticle).count() == 1


def test_partial_collection_status(session):
    report = make_report(
        [make_article()],
        failed_sources=("Cointelegraph",),
    )

    result = persist_collection_report(
        session,
        report,
    )

    assert result.status == "PARTIAL"
    assert result.saved_articles == 1
    assert result.failed_sources == ("Cointelegraph",)


def test_empty_report_is_handled(session):
    report = CollectionReport(
        articles=(),
        source_results=(),
        collected_count=0,
        duplicate_count=0,
        failed_sources=(),
    )

    result = persist_collection_report(
        session,
        report,
    )

    assert result.status == "EMPTY"
    assert result.saved_articles == 0
    assert session.query(DBNewsArticle).count() == 0


def test_invalid_article_rolls_back_transaction(session):
    valid_article = make_article()

    invalid_article = make_article(
        source="Cointelegraph",
        article_id="article-004",
        title="",
    )

    report = make_report([
        valid_article,
        invalid_article,
    ])

    with pytest.raises(ValueError):
        persist_collection_report(
            session,
            report,
        )

    assert session.query(DBNewsArticle).count() == 0
    assert session.query(DataSource).count() == 0

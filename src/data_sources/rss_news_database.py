
"""Persist RSS news collection reports in the existing news_articles table."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime, timezone

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from src.data_sources.rss_news_collector import (
    CollectionReport,
    NewsArticle as CollectedArticle,
    RSS_SOURCES,
)
from src.database.models import (
    DataSource,
    NewsArticle as DBNewsArticle,
)
from src.database.repositories import DataSourceRepository


SOURCE_TYPE = "rss"
SOURCE_PREFIX = "rss"


@dataclass(frozen=True)
class PersistenceResult:
    source_ids: tuple[int, ...]
    saved_articles: int
    duplicate_articles: int
    failed_sources: tuple[str, ...]
    status: str


def _utc_datetime(value: datetime) -> datetime:
    """Normalize timestamps to timezone-aware UTC."""

    if value.tzinfo is None or value.utcoffset() is None:
        return value.replace(tzinfo=timezone.utc)

    return value.astimezone(timezone.utc)


def _source_key(source_name: str) -> str:
    slug = re.sub(
        r"[^a-z0-9]+",
        "_",
        source_name.casefold(),
    ).strip("_")

    if not slug:
        raise ValueError("RSS source name cannot be empty.")

    return f"{SOURCE_PREFIX}:{slug}"


def _source_url_map() -> dict[str, str]:
    return {
        source.name: source.url
        for source in RSS_SOURCES
    }


def _get_or_create_source(
    repository: DataSourceRepository,
    source_name: str,
    source_url: str | None,
) -> DataSource:
    key = _source_key(source_name)

    source = repository.get_by_key(key)

    if source is None:
        return repository.create(
            source_key=key,
            name=source_name,
            source_type=SOURCE_TYPE,
            base_url=source_url,
            is_active=True,
            config={
                "provider": source_name,
                "feed_type": "RSS/Atom",
                "paid_api": False,
            },
        )

    repository.update(
        source,
        name=source_name,
        source_type=SOURCE_TYPE,
        base_url=source_url,
        is_active=True,
    )

    return source


def _already_exists(
    session: Session,
    article: CollectedArticle,
) -> bool:
    """Check persistent duplicates by URL or normalized title."""

    normalized_title_expression = (
        DBNewsArticle.payload["normalized_title"].as_string()
    )

    canonical_url_expression = (
        DBNewsArticle.payload["canonical_url"].as_string()
    )

    statement = (
        select(DBNewsArticle.id)
        .where(
            or_(
                DBNewsArticle.url == article.canonical_url,
                DBNewsArticle.url == article.url,
                canonical_url_expression == article.canonical_url,
                normalized_title_expression
                == article.normalized_title,
            )
        )
        .limit(1)
    )

    return session.scalar(statement) is not None


def _save_article(
    session: Session,
    article: CollectedArticle,
    source_id: int,
) -> None:
    collected_at = _utc_datetime(article.collected_at)

    content = article.content or article.summary

    payload = {
        "article_id": article.article_id,
        "source": article.source,
        "canonical_url": article.canonical_url,
        "normalized_title": article.normalized_title,
        "summary": article.summary,
        "content": article.content,
        "collected_at": collected_at.isoformat(),
        "feed_type": "RSS/Atom",
    }

    session.add(
        DBNewsArticle(
            source_id=source_id,
            external_id=article.article_id,
            title=article.title,
            content=content,
            url=article.canonical_url,
            category="crypto_news",
            language=None,
            sentiment_score=None,
            reliability_score=None,
            impact_score=None,
            published_at=(
                _utc_datetime(article.published_at)
                if article.published_at is not None
                else None
            ),
            fetched_at=collected_at,
            payload=payload,
        )
    )


def persist_collection_report(
    session: Session,
    report: CollectionReport,
) -> PersistenceResult:
    """Persist RSS articles atomically.

    The caller owns the session lifecycle.
    This function commits once after processing the report.
    Any exception triggers a full rollback.
    """

    source_repository = DataSourceRepository(session)
    source_urls = _source_url_map()

    source_ids: set[int] = set()
    source_objects: dict[str, DataSource] = {}

    saved_articles = 0
    duplicate_articles = 0

    try:
        for article in report.articles:
            if not article.title.strip():
                raise ValueError("Article title cannot be empty.")

            if not article.canonical_url.strip():
                raise ValueError("Canonical URL cannot be empty.")

            if not article.normalized_title.strip():
                raise ValueError("Normalized title cannot be empty.")

            source = source_objects.get(article.source)

            if source is None:
                source = _get_or_create_source(
                    source_repository,
                    article.source,
                    source_urls.get(article.source),
                )
                source_objects[article.source] = source

            if _already_exists(session, article):
                duplicate_articles += 1
                continue

            _save_article(
                session,
                article,
                source.id,
            )

            saved_articles += 1
            source_ids.add(source.id)

        now = datetime.now(timezone.utc)

        for source_name, result in zip(
            (
                item.source
                for item in report.source_results
            ),
            report.source_results,
        ):
            source = source_objects.get(source_name)

            if source is None:
                source = _get_or_create_source(
                    source_repository,
                    source_name,
                    source_urls.get(source_name),
                )
                source_objects[source_name] = source

            if result.success:
                source_repository.update(
                    source,
                    last_success_at=now,
                    last_error_at=None,
                )
            else:
                source_repository.update(
                    source,
                    last_error_at=now,
                )

            source_ids.add(source.id)

        session.commit()

        if report.failed_sources:
            status = (
                "PARTIAL"
                if saved_articles or duplicate_articles
                else "FAILED"
            )
        elif saved_articles or duplicate_articles:
            status = "SUCCESS"
        else:
            status = "EMPTY"

        return PersistenceResult(
            source_ids=tuple(sorted(source_ids)),
            saved_articles=saved_articles,
            duplicate_articles=duplicate_articles,
            failed_sources=tuple(report.failed_sources),
            status=status,
        )

    except Exception:
        session.rollback()
        raise

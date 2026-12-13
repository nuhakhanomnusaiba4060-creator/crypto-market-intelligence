
"""Cross-source verification for crypto news."""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass
from typing import Any
from urllib.parse import urlsplit, urlunsplit


@dataclass(frozen=True)
class NewsReference:
    source: str
    publisher_group: str | None
    title: str
    canonical_url: str | None = None
    official_source: bool = False


@dataclass(frozen=True)
class CrossSourceResult:
    status: str
    independent_source_count: int
    matched_sources: tuple[str, ...]
    publisher_groups: tuple[str, ...]
    official_sources: tuple[str, ...]

    def to_payload(self) -> dict[str, Any]:
        result = asdict(self)
        for key in (
            "matched_sources",
            "publisher_groups",
            "official_sources",
        ):
            result[key] = list(result[key])
        return result


def normalize_news_title(title: str) -> str:
    """Normalize a headline for exact duplicate matching."""
    return " ".join(re.findall(r"[a-z0-9]+", title.casefold()))


def normalize_news_url(url: str | None) -> str | None:
    """Remove tracking parameters and fragments from a URL."""
    if not url:
        return None

    parts = urlsplit(url.strip())
    if parts.scheme.lower() not in {"http", "https"} or not parts.netloc:
        return None

    return urlunsplit((
        parts.scheme.lower(),
        parts.netloc.lower(),
        parts.path.rstrip("/"),
        "",
        "",
    ))


def verify_cross_source(
    article: NewsReference,
    candidates: tuple[NewsReference, ...] | list[NewsReference],
) -> CrossSourceResult:
    """Find matching reports and count distinct known publisher groups."""

    if not article.title.strip() or not article.source.strip():
        raise ValueError("Article title and source are required.")

    target_title = normalize_news_title(article.title)
    target_url = normalize_news_url(article.canonical_url)

    matched: list[NewsReference] = []
    seen_sources = {article.source.casefold()}

    for candidate in candidates:
        if not candidate.title.strip() or not candidate.source.strip():
            continue

        source_key = candidate.source.casefold()
        if source_key in seen_sources:
            continue

        same_url = (
            target_url is not None
            and normalize_news_url(candidate.canonical_url) == target_url
        )
        same_title = (
            target_title
            and normalize_news_title(candidate.title) == target_title
        )

        if same_url or same_title:
            matched.append(candidate)
            seen_sources.add(source_key)

    groups = {
        item.publisher_group.strip().casefold()
        for item in (article, *matched)
        if item.publisher_group and item.publisher_group.strip()
    }

    official_sources = tuple(sorted({
        item.source
        for item in (article, *matched)
        if item.official_source
    }))

    if len(groups) >= 2:
        status = "CONFIRMED"
    elif not groups:
        status = "UNKNOWN"
    else:
        status = "UNVERIFIED"

    return CrossSourceResult(
        status=status,
        independent_source_count=len(groups),
        matched_sources=tuple(item.source for item in matched),
        publisher_groups=tuple(sorted(groups)),
        official_sources=official_sources,
    )


def article_cross_verification_payload(
    article: NewsReference,
    candidates: tuple[NewsReference, ...] | list[NewsReference],
) -> dict[str, Any]:
    """Build a JSON-compatible payload for news_articles.payload."""
    return {
        "cross_source_verification": verify_cross_source(
            article, candidates
        ).to_payload()
    }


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

    if parts.scheme.lower() not in {"http", "https"}:
        return None

    if not parts.netloc:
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
    """Verify matching reports across distinct publisher groups."""

    if not isinstance(article, NewsReference):
        raise TypeError("article must be a NewsReference instance.")

    if not article.title.strip() or not article.source.strip():
        raise ValueError("Article title and source are required.")

    target_title = normalize_news_title(article.title)
    target_url = normalize_news_url(article.canonical_url)

    matched: list[NewsReference] = []
    seen_sources = {article.source.casefold()}

    for candidate in candidates:
        if not isinstance(candidate, NewsReference):
            raise TypeError("Every candidate must be a NewsReference.")

        if not candidate.title.strip() or not candidate.source.strip():
            continue

        source_key = candidate.source.casefold()

        if source_key in seen_sources:
            continue

        candidate_url = normalize_news_url(candidate.canonical_url)

        same_url = (
            target_url is not None
            and candidate_url == target_url
        )

        same_title = (
            bool(target_title)
            and normalize_news_title(candidate.title) == target_title
        )

        if same_url or same_title:
            matched.append(candidate)
            seen_sources.add(source_key)

    all_articles = (article, *matched)

    groups = {
        item.publisher_group.strip().casefold()
        for item in all_articles
        if item.publisher_group
        and item.publisher_group.strip()
    }

    official_sources = tuple(sorted({
        item.source
        for item in all_articles
        if item.official_source
    }))

    # The original article's publisher identity must be known.
    if not article.publisher_group or not article.publisher_group.strip():
        status = "UNKNOWN"
        independent_count = 0

    elif len(groups) >= 2:
        status = "CONFIRMED"
        independent_count = len(groups)

    else:
        status = "UNVERIFIED"
        independent_count = len(groups)

    return CrossSourceResult(
        status=status,
        independent_source_count=independent_count,
        matched_sources=tuple(item.source for item in matched),
        publisher_groups=tuple(sorted(groups)),
        official_sources=official_sources,
    )


def article_cross_verification_payload(
    article: NewsReference,
    candidates: tuple[NewsReference, ...] | list[NewsReference],
) -> dict[str, Any]:
    """Build a JSON-compatible database payload."""

    return {
        "cross_source_verification": verify_cross_source(
            article,
            candidates,
        ).to_payload()
    }

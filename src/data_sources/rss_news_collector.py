
from __future__ import annotations

import hashlib
import re
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

from dataclasses import dataclass
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from typing import Iterable


TIMEOUT = 25
MAX_RESPONSE_BYTES = 5 * 1024 * 1024
MAX_RETRIES = 1
DEFAULT_RETRY_WAIT = 15
MAX_RETRY_WAIT = 60

USER_AGENT = (
    "CryptoMarketIntelligence/1.0 "
    "(contact: nuhakhanomnusaiba4060@gmail.com)"
)


@dataclass(frozen=True)
class RSSSource:
    name: str
    url: str


RSS_SOURCES = (
    RSSSource(
        name="CoinDesk",
        url="https://www.coindesk.com/arc/outboundfeeds/rss/",
    ),
    RSSSource(
        name="Cointelegraph",
        url="https://cointelegraph.com/rss",
    ),
    RSSSource(
        name="Decrypt",
        url="https://decrypt.co/feed",
    ),
    RSSSource(
        name="Ethereum Foundation",
        url="https://blog.ethereum.org/en/feed.xml",
    ),
    RSSSource(
        name="Bitcoin Magazine",
        url="https://bitcoinmagazine.com/feed",
    ),
)


@dataclass(frozen=True)
class NewsArticle:
    article_id: str
    source: str
    title: str
    url: str
    canonical_url: str
    normalized_title: str
    published_at: datetime | None
    collected_at: datetime
    summary: str | None
    content: str | None


@dataclass(frozen=True)
class SourceCollectionResult:
    source: str
    articles: tuple[NewsArticle, ...]
    success: bool
    error: str | None = None


@dataclass(frozen=True)
class CollectionReport:
    articles: tuple[NewsArticle, ...]
    source_results: tuple[SourceCollectionResult, ...]
    collected_count: int
    duplicate_count: int
    failed_sources: tuple[str, ...]


class RSSCollectionError(Exception):
    """Raised when an RSS source cannot be collected."""


def _local_name(tag: str) -> str:
    return tag.rsplit("}", 1)[-1].lower()


def _clean_text(value: str | None) -> str | None:
    if not value:
        return None

    cleaned = re.sub(
        r"\s+",
        " ",
        value,
    ).strip()

    return cleaned or None


def _element_text(
    element: ET.Element,
    names: set[str],
) -> str | None:
    for child in element.iter():
        if _local_name(child.tag) in names:
            value = _clean_text(
                "".join(child.itertext())
            )

            if value:
                return value

    return None


def normalize_title(title: str) -> str:
    """Normalize a title for duplicate detection."""

    normalized = title.casefold()
    normalized = re.sub(
        r"[^\w\s]",
        " ",
        normalized,
    )
    normalized = re.sub(
        r"\s+",
        " ",
        normalized,
    )

    return normalized.strip()


def canonicalize_url(url: str) -> str:
    """Remove fragments and common tracking parameters."""

    parsed = urllib.parse.urlsplit(url.strip())

    if parsed.scheme.lower() not in {"http", "https"}:
        raise RSSCollectionError(
            "Article URL must use HTTP or HTTPS."
        )

    if not parsed.netloc:
        raise RSSCollectionError(
            "Article URL has no hostname."
        )

    tracking_parameters = {
        "fbclid",
        "gclid",
        "mc_cid",
        "mc_eid",
        "ref",
    }

    query_items = urllib.parse.parse_qsl(
        parsed.query,
        keep_blank_values=True,
    )

    filtered_query = [
        (key, value)
        for key, value in query_items
        if not key.lower().startswith("utm_")
        and key.lower() not in tracking_parameters
    ]

    normalized_query = urllib.parse.urlencode(
        filtered_query,
        doseq=True,
    )

    return urllib.parse.urlunsplit(
        (
            parsed.scheme.lower(),
            parsed.netloc.lower(),
            parsed.path.rstrip("/") or "/",
            normalized_query,
            "",
        )
    )


def _parse_datetime(value: str | None) -> datetime | None:
    """Parse a publication timestamp without inventing one."""

    if not value:
        return None

    value = value.strip()

    try:
        parsed = datetime.fromisoformat(
            value.replace("Z", "+00:00")
        )

    except ValueError:
        try:
            parsed = parsedate_to_datetime(value)

        except (TypeError, ValueError, OverflowError):
            return None

    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=timezone.utc)

    return parsed.astimezone(timezone.utc)


def _extract_article_link(
    element: ET.Element,
) -> str | None:
    for child in element.iter():
        if _local_name(child.tag) != "link":
            continue

        href = child.attrib.get("href")

        if href:
            return href.strip()

        if child.text and child.text.strip():
            return child.text.strip()

    return None


def _retry_wait_seconds(
    retry_after: str | None,
) -> float:
    if not retry_after:
        return DEFAULT_RETRY_WAIT

    try:
        return min(
            max(float(retry_after), 1),
            MAX_RETRY_WAIT,
        )
    except ValueError:
        return DEFAULT_RETRY_WAIT


def fetch_feed(source: RSSSource) -> bytes:
    """Fetch an RSS/Atom feed with bounded 429 retry."""

    headers = {
        "User-Agent": USER_AGENT,
        "Accept": (
            "application/rss+xml, "
            "application/atom+xml, "
            "application/xml, "
            "text/xml, */*"
        ),
    }

    for attempt in range(MAX_RETRIES + 1):
        request = urllib.request.Request(
            source.url,
            headers=headers,
            method="GET",
        )

        try:
            with urllib.request.urlopen(
                request,
                timeout=TIMEOUT,
            ) as response:
                raw = response.read(
                    MAX_RESPONSE_BYTES + 1
                )

            if len(raw) > MAX_RESPONSE_BYTES:
                raise RSSCollectionError(
                    f"{source.name}: Response too large."
                )

            if not raw.strip():
                raise RSSCollectionError(
                    f"{source.name}: Empty response."
                )

            return raw

        except urllib.error.HTTPError as exc:
            if (
                exc.code == 429
                and attempt < MAX_RETRIES
            ):
                wait_seconds = _retry_wait_seconds(
                    exc.headers.get("Retry-After")
                )
                time.sleep(wait_seconds)
                continue

            raise RSSCollectionError(
                f"{source.name}: HTTP {exc.code}"
            ) from None

        except urllib.error.URLError as exc:
            raise RSSCollectionError(
                f"{source.name}: Connection error: "
                f"{exc.reason}"
            ) from None

        except TimeoutError:
            raise RSSCollectionError(
                f"{source.name}: Request timed out."
            ) from None

    raise RSSCollectionError(
        f"{source.name}: Request failed."
    )


def parse_feed(
    source: RSSSource,
    raw: bytes,
) -> tuple[NewsArticle, ...]:
    """Parse RSS, RDF and Atom feeds into normalized articles."""

    upper_raw = raw.upper()

    if b"<!DOCTYPE" in upper_raw or b"<!ENTITY" in upper_raw:
        raise RSSCollectionError(
            f"{source.name}: DTD/entity declarations rejected."
        )

    try:
        root = ET.fromstring(raw)

    except ET.ParseError as exc:
        raise RSSCollectionError(
            f"{source.name}: Invalid XML: {exc}"
        ) from None

    root_name = _local_name(root.tag)

    if root_name == "rss":
        entries = [
            item
            for item in root.iter()
            if _local_name(item.tag) == "item"
        ]

    elif root_name == "feed":
        entries = [
            item
            for item in root
            if _local_name(item.tag) == "entry"
        ]

    elif root_name == "rdf":
        entries = [
            item
            for item in root
            if _local_name(item.tag) == "item"
        ]

    else:
        raise RSSCollectionError(
            f"{source.name}: Unsupported XML root: {root_name}"
        )

    collected_at = datetime.now(timezone.utc)
    articles: list[NewsArticle] = []

    for entry in entries:
        title = _element_text(
            entry,
            {"title"},
        )

        raw_url = _extract_article_link(entry)

        if not title or not raw_url:
            continue

        try:
            canonical_url = canonicalize_url(raw_url)

        except RSSCollectionError:
            continue

        normalized_title = normalize_title(title)

        if not normalized_title:
            continue

        published_text = _element_text(
            entry,
            {
                "pubdate",
                "published",
                "updated",
                "date",
            },
        )

        published_at = _parse_datetime(
            published_text
        )

        summary = _element_text(
            entry,
            {
                "description",
                "summary",
                "subtitle",
            },
        )

        content = _element_text(
            entry,
            {
                "encoded",
                "content",
            },
        )

        identity = (
            f"{canonical_url}|{normalized_title}"
        )

        article_id = hashlib.sha256(
            identity.encode("utf-8")
        ).hexdigest()

        articles.append(
            NewsArticle(
                article_id=article_id,
                source=source.name,
                title=title,
                url=raw_url,
                canonical_url=canonical_url,
                normalized_title=normalized_title,
                published_at=published_at,
                collected_at=collected_at,
                summary=summary,
                content=content,
            )
        )

    return tuple(articles)


class RSSNewsCollector:
    """Collect normalized news articles from configured RSS sources."""

    def __init__(
        self,
        sources: Iterable[RSSSource] = RSS_SOURCES,
    ) -> None:
        self.sources = tuple(sources)

    def collect_source(
        self,
        source: RSSSource,
    ) -> SourceCollectionResult:
        """Collect one source independently."""

        try:
            raw = fetch_feed(source)
            articles = parse_feed(
                source,
                raw,
            )

            return SourceCollectionResult(
                source=source.name,
                articles=articles,
                success=True,
            )

        except RSSCollectionError as exc:
            return SourceCollectionResult(
                source=source.name,
                articles=(),
                success=False,
                error=str(exc),
            )

    def collect_all(self) -> CollectionReport:
        """Collect all sources and remove duplicates."""

        source_results: list[SourceCollectionResult] = []
        unique_articles: list[NewsArticle] = []

        seen_urls: set[str] = set()
        seen_titles: set[str] = set()

        duplicate_count = 0

        for source in self.sources:
            result = self.collect_source(source)
            source_results.append(result)

            if not result.success:
                continue

            for article in result.articles:
                if (
                    article.canonical_url in seen_urls
                    or article.normalized_title in seen_titles
                ):
                    duplicate_count += 1
                    continue

                seen_urls.add(article.canonical_url)
                seen_titles.add(
                    article.normalized_title
                )

                unique_articles.append(article)

        failed_sources = tuple(
            result.source
            for result in source_results
            if not result.success
        )

        return CollectionReport(
            articles=tuple(unique_articles),
            source_results=tuple(source_results),
            collected_count=len(unique_articles),
            duplicate_count=duplicate_count,
            failed_sources=failed_sources,
        )

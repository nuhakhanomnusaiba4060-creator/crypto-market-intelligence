
from __future__ import annotations

import time
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET

from dataclasses import dataclass
from email.utils import parsedate_to_datetime
from datetime import datetime, timezone
from typing import Any

import pytest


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


RSS_SOURCES = [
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
]


class RSSSmokeTestError(Exception):
    """Raised when an RSS feed smoke test fails."""


def _retry_wait_seconds(
    retry_after: str | None,
) -> float:
    """Calculate a bounded retry delay."""

    if not retry_after:
        return DEFAULT_RETRY_WAIT

    try:
        return min(
            max(float(retry_after), 1),
            MAX_RETRY_WAIT,
        )
    except ValueError:
        pass

    try:
        retry_date = parsedate_to_datetime(retry_after)

        if retry_date.tzinfo is None:
            retry_date = retry_date.replace(
                tzinfo=timezone.utc
            )

        seconds = (
            retry_date - datetime.now(timezone.utc)
        ).total_seconds()

        return min(
            max(seconds, 1),
            MAX_RETRY_WAIT,
        )

    except (TypeError, ValueError, OverflowError):
        return DEFAULT_RETRY_WAIT


def fetch_feed(source: RSSSource) -> bytes:
    """Download an RSS or Atom feed with limited 429 retry."""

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
                status = response.status

                if status != 200:
                    raise RSSSmokeTestError(
                        f"{source.name}: HTTP {status}"
                    )

                raw = response.read(
                    MAX_RESPONSE_BYTES + 1
                )

                if len(raw) > MAX_RESPONSE_BYTES:
                    raise RSSSmokeTestError(
                        f"{source.name}: Feed exceeds "
                        "maximum response size."
                    )

                if not raw.strip():
                    raise RSSSmokeTestError(
                        f"{source.name}: Empty feed response."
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

            raise RSSSmokeTestError(
                f"{source.name}: HTTP {exc.code}"
            ) from None

        except urllib.error.URLError as exc:
            raise RSSSmokeTestError(
                f"{source.name}: Connection error: "
                f"{exc.reason}"
            ) from None

        except TimeoutError:
            raise RSSSmokeTestError(
                f"{source.name}: Request timed out."
            ) from None

    raise RSSSmokeTestError(
        f"{source.name}: Request failed after retry."
    )


def local_name(tag: str) -> str:
    """Return an XML tag without its namespace."""

    return tag.rsplit("}", 1)[-1].lower()


def extract_text(
    element: ET.Element,
    names: set[str],
) -> str | None:
    """Extract the first non-empty matching child text."""

    for child in element.iter():
        if local_name(child.tag) in names:
            value = "".join(child.itertext()).strip()

            if value:
                return value

    return None


def validate_feed(
    source: RSSSource,
    raw: bytes,
) -> dict[str, Any]:
    """Validate RSS, RDF or Atom XML structure."""

    upper_raw = raw.upper()

    if b"<!DOCTYPE" in upper_raw or b"<!ENTITY" in upper_raw:
        raise RSSSmokeTestError(
            f"{source.name}: DTD or entity declarations "
            "are not accepted."
        )

    try:
        root = ET.fromstring(raw)

    except ET.ParseError as exc:
        raise RSSSmokeTestError(
            f"{source.name}: Invalid XML: {exc}"
        ) from None

    root_name = local_name(root.tag)

    if root_name == "rss":
        entries = [
            element
            for element in root.iter()
            if local_name(element.tag) == "item"
        ]

    elif root_name == "feed":
        entries = [
            element
            for element in root
            if local_name(element.tag) == "entry"
        ]

    elif root_name == "rdf":
        entries = [
            element
            for element in root
            if local_name(element.tag) == "item"
        ]

    else:
        raise RSSSmokeTestError(
            f"{source.name}: Unsupported feed root: "
            f"{root_name}"
        )

    if not entries:
        raise RSSSmokeTestError(
            f"{source.name}: No RSS items or Atom entries."
        )

    first_entry = entries[0]

    title = extract_text(
        first_entry,
        {"title"},
    )

    if not title:
        raise RSSSmokeTestError(
            f"{source.name}: First article has no title."
        )

    link = extract_text(
        first_entry,
        {"link"},
    )

    if not link:
        link_element = next(
            (
                element
                for element in first_entry.iter()
                if local_name(element.tag) == "link"
                and element.attrib.get("href")
            ),
            None,
        )

        if link_element is not None:
            link = link_element.attrib["href"]

    if not link:
        raise RSSSmokeTestError(
            f"{source.name}: First article has no link."
        )

    return {
        "source": source.name,
        "feed_type": root_name,
        "article_count": len(entries),
        "first_article_title": title,
        "first_article_link": link,
    }


@pytest.mark.parametrize(
    "source",
    RSS_SOURCES,
    ids=lambda source: source.name,
)
def test_rss_source(source: RSSSource) -> None:
    """Test one RSS or Atom source independently."""

    try:
        raw = fetch_feed(source)
        result = validate_feed(source, raw)

    except RSSSmokeTestError as exc:
        message = str(exc)

        if (
            "HTTP 403" in message
            or "HTTP 429" in message
            or "HTTP 500" in message
            or "HTTP 502" in message
            or "HTTP 503" in message
            or "HTTP 504" in message
        ):
            pytest.skip(
                f"Temporary or access restriction: {message}"
            )

        raise

    assert result["article_count"] > 0
    assert result["first_article_title"]
    assert result["first_article_link"].startswith(
        ("http://", "https://")
    )

    print(
        f"\nPASS: {result['source']}"
        f" | Type: {result['feed_type']}"
        f" | Articles: {result['article_count']}"
    )


if __name__ == "__main__":
    raise SystemExit(
        pytest.main(
            [
                "-vv",
                "-rs",
                __file__,
            ]
        )
    )


from datetime import datetime, timedelta, timezone

import pytest

from src.data_sources.news_freshness import (
    article_freshness_payload,
    calculate_freshness,
)


NOW = datetime(2026, 12, 13, 12, 0, tzinfo=timezone.utc)


@pytest.mark.parametrize(
    ("hours_old", "expected_status"),
    [
        (0, "BREAKING"),
        (6, "BREAKING"),
        (6.01, "FRESH"),
        (24, "FRESH"),
        (24.01, "RECENT"),
        (72, "RECENT"),
        (72.01, "AGING"),
        (168, "AGING"),
        (168.01, "STALE"),
        (720, "STALE"),
    ],
)
def test_freshness_status_boundaries(hours_old, expected_status):
    published_at = NOW - timedelta(hours=hours_old)

    result = calculate_freshness(
        published_at=published_at,
        evaluated_at=NOW,
    )

    assert result.status == expected_status
    assert result.score is not None
    assert 0 <= result.score <= 100


def test_freshness_score_is_100_at_publication():
    result = calculate_freshness(NOW, NOW)

    assert result.status == "BREAKING"
    assert result.score == 100.0
    assert result.age_hours == 0.0


def test_freshness_score_halves_after_48_hours():
    published_at = NOW - timedelta(hours=48)

    result = calculate_freshness(published_at, NOW)

    assert result.score == 50.0


def test_freshness_score_is_25_after_96_hours():
    published_at = NOW - timedelta(hours=96)

    result = calculate_freshness(published_at, NOW)

    assert result.score == 25.0


def test_missing_publication_time_is_unknown():
    result = calculate_freshness(None, NOW)

    assert result.status == "UNKNOWN"
    assert result.score is None
    assert result.age_hours is None
    assert result.published_at is None


def test_future_publication_time_is_invalid():
    published_at = NOW + timedelta(hours=1)

    result = calculate_freshness(published_at, NOW)

    assert result.status == "INVALID_TIMESTAMP"
    assert result.score is None
    assert result.age_hours is None


def test_naive_datetime_is_treated_as_utc():
    naive_now = datetime(2026, 12, 13, 12, 0)
    naive_published = naive_now - timedelta(hours=24)

    result = calculate_freshness(naive_published, naive_now)

    assert result.status == "FRESH"
    assert result.age_hours == 24.0
    assert result.published_at.endswith("+00:00")


def test_article_payload_contains_freshness():
    class Article:
        published_at = NOW - timedelta(hours=48)

    payload = article_freshness_payload(Article(), NOW)

    assert "freshness" in payload
    assert payload["freshness"]["status"] == "RECENT"
    assert payload["freshness"]["score"] == 50.0
    assert payload["freshness"]["half_life_hours"] == 48.0


import pytest

from src.data_sources.news_cross_verification import (
    NewsReference,
    article_cross_verification_payload,
    verify_cross_source,
)


def article(source, group, title="Bitcoin ETF update", official=False):
    return NewsReference(
        source=source,
        publisher_group=group,
        title=title,
        official_source=official,
    )


def test_independent_sources_confirm_news():
    result = verify_cross_source(
        article("CoinDesk", "group_a"),
        [
            article("Decrypt", "group_b"),
            article("Bitcoin Magazine", "group_c"),
        ],
    )
    assert result.status == "CONFIRMED"
    assert result.independent_source_count == 3


def test_same_publisher_group_is_not_independent():
    result = verify_cross_source(
        article("Publisher A", "group_a"),
        [article("Publisher A subsidiary", "group_a")],
    )
    assert result.status == "UNVERIFIED"
    assert result.independent_source_count == 1


def test_different_headline_is_not_matched():
    result = verify_cross_source(
        article("CoinDesk", "group_a"),
        [article("Decrypt", "group_b", "Ethereum network update")],
    )
    assert result.status == "UNVERIFIED"
    assert result.matched_sources == ()


def test_missing_publisher_group_is_unknown():
    result = verify_cross_source(
        article("Unknown News", None),
        [article("Decrypt", "group_b")],
    )
    assert result.status == "UNKNOWN"


def test_official_source_is_recorded():
    result = verify_cross_source(
        article("CoinDesk", "group_a"),
        [article("Official Project", "project", official=True)],
    )
    assert "Official Project" in result.official_sources


def test_tracking_parameters_do_not_prevent_url_match():
    first = NewsReference(
        "CoinDesk", "group_a", "Bitcoin update",
        "https://example.com/news?utm_source=one",
    )
    second = NewsReference(
        "Decrypt", "group_b", "Different headline",
        "https://example.com/news?utm_source=two",
    )

    result = verify_cross_source(first, [second])

    assert result.status == "CONFIRMED"
    assert result.matched_sources == ("Decrypt",)


def test_empty_article_title_is_rejected():
    with pytest.raises(ValueError):
        verify_cross_source(
            article("CoinDesk", "group_a", ""),
            [],
        )


def test_payload_is_json_compatible():
    payload = article_cross_verification_payload(
        article("CoinDesk", "group_a"),
        [article("Decrypt", "group_b")],
    )

    assert payload["cross_source_verification"]["status"] == "CONFIRMED"

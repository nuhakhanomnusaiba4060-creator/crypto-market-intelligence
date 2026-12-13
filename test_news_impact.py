
import pytest

from src.data_sources.news_impact import (
    article_impact_payload,
    classify_impact,
    detect_topics,
)


@pytest.mark.parametrize(
    ("direction", "magnitude", "expected"),
    [
        (1, 90, "HIGH_POSITIVE"),
        (1, 65, "MEDIUM_POSITIVE"),
        (1, 25, "LOW_POSITIVE"),
        (0, 0, "NEUTRAL"),
        (-1, 25, "LOW_NEGATIVE"),
        (-1, 65, "MEDIUM_NEGATIVE"),
        (-1, 90, "HIGH_NEGATIVE"),
    ],
)
def test_impact_classification(direction, magnitude, expected):
    result = classify_impact(
        "Bitcoin market update",
        direction,
        magnitude,
        True,
    )
    assert result.status == expected
    assert result.evidence_verified is True


def test_missing_evidence_returns_unknown():
    result = classify_impact("Bitcoin market update")
    assert result.status == "UNKNOWN"
    assert result.score is None


def test_unverified_evidence_returns_unknown():
    result = classify_impact(
        "Ethereum protocol update", 1, 90, False
    )
    assert result.status == "UNKNOWN"


def test_topics_detection():
    topics = detect_topics(
        "Bitcoin and Ethereum face new SEC regulation "
        "after an exchange hack."
    )
    assert {"BTC", "ETH", "REGULATION", "EXCHANGE", "SECURITY"} <= set(topics)


def test_neutral_requires_zero_magnitude():
    with pytest.raises(ValueError):
        classify_impact("Bitcoin update", 0, 20, True)


def test_invalid_direction():
    with pytest.raises(ValueError):
        classify_impact("Bitcoin update", 2, 50, True)


def test_invalid_magnitude():
    with pytest.raises(ValueError):
        classify_impact("Bitcoin update", 1, 150, True)


def test_zero_magnitude_rejected():
    with pytest.raises(ValueError):
        classify_impact("Bitcoin update", 1, 0, True)


def test_payload():
    payload = article_impact_payload(
        "Bitcoin market update", -1, 85, True
    )
    assert payload["impact"]["status"] == "HIGH_NEGATIVE"
    assert payload["impact"]["score"] == -85
    assert "BTC" in payload["impact"]["topics"]

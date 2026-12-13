
from datetime import datetime, timezone

import pytest

from src.data_sources.news_reliability import (
    ReliabilityEvidence,
    article_reliability_payload,
    calculate_reliability,
)


NOW = datetime(2026, 12, 13, 12, 0, tzinfo=timezone.utc)


def test_fully_supported_news_gets_verified_status():
    evidence = ReliabilityEvidence(
        source_identified=True,
        primary_source_verified=True,
        independent_confirmations=3,
        historical_accuracy=0.95,
        historical_sample_size=100,
    )

    result = calculate_reliability(evidence, NOW)

    assert result.status == "VERIFIED"
    assert result.score == 99.0
    assert result.evidence_coverage == 100.0


def test_missing_evidence_is_not_invented():
    result = calculate_reliability(ReliabilityEvidence(), NOW)

    assert result.status == "UNKNOWN"
    assert result.score is None
    assert result.evidence_coverage == 0.0


def test_identified_source_without_other_evidence_is_provisional():
    evidence = ReliabilityEvidence(source_identified=True)

    result = calculate_reliability(evidence, NOW)

    assert result.status == "PROVISIONAL"
    assert result.score == 30.0
    assert result.evidence_coverage == 30.0


def test_anonymous_source_gets_no_identity_points():
    evidence = ReliabilityEvidence(
        anonymous_source=True,
        primary_source_verified=True,
        independent_confirmations=2,
    )

    result = calculate_reliability(evidence, NOW)

    assert result.source_identity_score == 0.0
    assert result.score == 45.0
    assert result.status == "PROVISIONAL"


def test_no_primary_source_evidence_gets_zero_points():
    evidence = ReliabilityEvidence(
        source_identified=True,
        primary_source_verified=False,
        independent_confirmations=3,
    )

    result = calculate_reliability(evidence, NOW)

    assert result.primary_evidence_score == 0.0
    assert result.score == 55.0
    assert result.status == "LOW"


@pytest.mark.parametrize(
    ("count", "expected"),
    [
        (0, 0.0),
        (1, 12.5),
        (2, 20.0),
        (3, 25.0),
        (10, 25.0),
    ],
)
def test_independent_confirmation_scoring(count, expected):
    result = calculate_reliability(
        ReliabilityEvidence(independent_confirmations=count),
        NOW,
    )

    assert result.confirmation_score == expected


def test_historical_accuracy_requires_minimum_sample_size():
    evidence = ReliabilityEvidence(
        source_identified=True,
        historical_accuracy=0.95,
        historical_sample_size=5,
    )

    result = calculate_reliability(evidence, NOW)

    assert result.historical_accuracy_score is None
    assert result.evidence_coverage == 30.0
    assert result.status == "PROVISIONAL"


def test_historical_accuracy_is_scored_with_sufficient_samples():
    evidence = ReliabilityEvidence(
        historical_accuracy=0.80,
        historical_sample_size=20,
    )

    result = calculate_reliability(evidence, NOW)

    assert result.historical_accuracy_score == 16.0
    assert result.score == 16.0


def test_invalid_historical_accuracy_is_rejected():
    evidence = ReliabilityEvidence(
        historical_accuracy=1.5,
        historical_sample_size=20,
    )

    with pytest.raises(ValueError):
        calculate_reliability(evidence, NOW)


def test_negative_confirmation_count_is_rejected():
    evidence = ReliabilityEvidence(independent_confirmations=-1)

    with pytest.raises(ValueError):
        calculate_reliability(evidence, NOW)


def test_article_payload_contains_reliability():
    evidence = ReliabilityEvidence(
        source_identified=True,
        primary_source_verified=True,
        independent_confirmations=2,
    )

    payload = article_reliability_payload(evidence, NOW)

    assert "reliability" in payload
    assert payload["reliability"]["score"] == 75.0
    assert payload["reliability"]["status"] == "MODERATE"


def test_naive_evaluation_time_is_treated_as_utc():
    naive_now = datetime(2026, 12, 13, 12, 0)

    result = calculate_reliability(
        ReliabilityEvidence(source_identified=True),
        naive_now,
    )

    assert result.evaluated_at.endswith("+00:00")

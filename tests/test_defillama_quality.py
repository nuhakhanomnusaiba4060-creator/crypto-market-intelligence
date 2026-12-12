
from datetime import datetime, timedelta, timezone

import pytest

from src.data_sources.defillama.collector import (
    CollectionReport,
    CollectedDataset,
)
from src.data_sources.defillama.quality import (
    DeFiLlamaQualityValidator,
)


NOW = datetime(2026, 12, 12, 0, 0, tzinfo=timezone.utc)


def make_dataset(name, data, collected_at=NOW):
    if isinstance(data, list):
        count = len(data)
    elif isinstance(data, dict):
        count = len(data)
    else:
        count = 1

    return CollectedDataset(
        name=name,
        endpoint="/test",
        source="https://api.llama.fi",
        collected_at=collected_at,
        data=data,
        record_count=count,
    )


def make_complete_report():
    return CollectionReport(
        started_at=NOW,
        finished_at=NOW,
        datasets={
            "protocol_tvl": make_dataset(
                "protocol_tvl",
                [{"name": "Aave", "tvl": 100}],
            ),
            "chain_tvl": make_dataset(
                "chain_tvl",
                [{"name": "Ethereum", "tvl": 200}],
            ),
            "historical_chain_tvl": make_dataset(
                "historical_chain_tvl",
                [[NOW.timestamp(), 200]],
            ),
            "stablecoins": make_dataset(
                "stablecoins",
                {"peggedAssets": [{"name": "USDT"}]},
            ),
            "stablecoin_historical": make_dataset(
                "stablecoin_historical",
                [[NOW.timestamp(), 100]],
            ),
            "dex_volume": make_dataset(
                "dex_volume",
                {"total24h": 1000},
            ),
            "fees": make_dataset(
                "fees",
                {"total24h": 50},
            ),
            "revenue": make_dataset(
                "revenue",
                {"total24h": 25},
            ),
        },
    )


def test_complete_report_has_no_missing_datasets():
    report = make_complete_report()

    result = DeFiLlamaQualityValidator().validate(
        report,
        now=NOW,
    )

    assert result.missing_datasets == []
    assert result.status == "WARNING"


def test_missing_dataset_is_error():
    report = make_complete_report()
    report.datasets.pop("dex_volume")

    result = DeFiLlamaQualityValidator().validate(
        report,
        now=NOW,
    )

    assert "dex_volume" in result.missing_datasets
    assert result.status == "FAILED"


def test_stale_collection_is_warning():
    report = make_complete_report()
    old_time = NOW - timedelta(hours=5)

    report.datasets["protocol_tvl"] = make_dataset(
        "protocol_tvl",
        [{"name": "Aave", "tvl": 100}],
        old_time,
    )

    result = DeFiLlamaQualityValidator().validate(
        report,
        now=NOW,
    )

    codes = {
        issue.code for issue in result.datasets[
            "protocol_tvl"
        ].issues
    }

    assert "STALE_COLLECTION" in codes


def test_duplicate_protocol_is_detected():
    report = make_complete_report()

    report.datasets["protocol_tvl"] = make_dataset(
        "protocol_tvl",
        [
            {"name": "Aave", "tvl": 100},
            {"name": "Aave", "tvl": 120},
        ],
    )

    result = DeFiLlamaQualityValidator().validate(
        report,
        now=NOW,
    )

    codes = {
        issue.code for issue in result.datasets[
            "protocol_tvl"
        ].issues
    }

    assert "POSSIBLE_DUPLICATE" in codes


def test_negative_tvl_is_error():
    report = make_complete_report()

    report.datasets["protocol_tvl"] = make_dataset(
        "protocol_tvl",
        [{"name": "Aave", "tvl": -100}],
    )

    result = DeFiLlamaQualityValidator().validate(
        report,
        now=NOW,
    )

    codes = {
        issue.code for issue in result.datasets[
            "protocol_tvl"
        ].issues
    }

    assert "NEGATIVE_METRIC" in codes
    assert result.status == "FAILED"


def test_nan_value_is_error():
    report = make_complete_report()

    report.datasets["protocol_tvl"] = make_dataset(
        "protocol_tvl",
        [{"name": "Aave", "tvl": float("nan")}],
    )

    result = DeFiLlamaQualityValidator().validate(
        report,
        now=NOW,
    )

    codes = {
        issue.code for issue in result.datasets[
            "protocol_tvl"
        ].issues
    }

    assert "NON_FINITE_VALUE" in codes


def test_unknown_source_timestamp_is_warning():
    report = make_complete_report()

    result = DeFiLlamaQualityValidator().validate(
        report,
        now=NOW,
    )

    assert any(
        issue.code == "SOURCE_TIMESTAMP_UNKNOWN"
        for issue in result.issues
    )


def test_naive_collection_timestamp_is_error():
    report = make_complete_report()

    report.datasets["protocol_tvl"] = make_dataset(
        "protocol_tvl",
        [{"name": "Aave", "tvl": 100}],
        datetime(2026, 12, 12),
    )

    result = DeFiLlamaQualityValidator().validate(
        report,
        now=NOW,
    )

    codes = {
        issue.code for issue in result.datasets[
            "protocol_tvl"
        ].issues
    }

    assert "NAIVE_COLLECTION_TIMESTAMP" in codes


def test_naive_validation_time_is_rejected():
    report = make_complete_report()

    with pytest.raises(ValueError):
        DeFiLlamaQualityValidator().validate(
            report,
            now=datetime(2026, 12, 12),
        )


def test_negative_zero_is_allowed():
    report = make_complete_report()

    report.datasets["protocol_tvl"] = make_dataset(
        "protocol_tvl",
        [{"name": "Aave", "tvl": 0}],
    )

    result = DeFiLlamaQualityValidator().validate(
        report,
        now=NOW,
    )

    codes = {
        issue.code for issue in result.datasets[
            "protocol_tvl"
        ].issues
    }

    assert "NEGATIVE_METRIC" not in codes


def test_future_collection_timestamp_is_error():
    report = make_complete_report()

    report.datasets["protocol_tvl"] = make_dataset(
        "protocol_tvl",
        [{"name": "Aave", "tvl": 100}],
        NOW + timedelta(hours=1),
    )

    result = DeFiLlamaQualityValidator().validate(
        report,
        now=NOW,
    )

    codes = {
        issue.code for issue in result.datasets[
            "protocol_tvl"
        ].issues
    }

    assert "FUTURE_COLLECTION_TIMESTAMP" in codes

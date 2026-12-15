from __future__ import annotations

from datetime import datetime, timezone

import pytest

from src.research.cbbi import CBBIDataError, parse_cbbi_history


NOW = datetime(2026, 12, 15, tzinfo=timezone.utc)


def test_parse_cbbi_history_normalizes_and_sorts_values():
    payload = {
        "Confidence": {
            "1765756800": 0.42,
            "1765843200": 0.57,
        }
    }
    result = parse_cbbi_history(payload, fetched_at=NOW)

    assert result["status"] == "success"
    assert result["latest_value"] == 57.0
    assert result["observation_count"] == 2
    assert result["history"][0]["timestamp"] < result["history"][1]["timestamp"]


def test_parse_cbbi_history_ignores_invalid_observations():
    payload = {
        "Confidence": {
            "invalid": 0.5,
            "1765756800": float("nan"),
            "1765843200": True,
            "1765929600": 1.5,
            "1766016000": 0.25,
        }
    }
    result = parse_cbbi_history(payload, fetched_at=NOW)

    assert result["observation_count"] == 1
    assert result["latest_value"] == 25.0


def test_parse_cbbi_history_rejects_missing_series():
    with pytest.raises(CBBIDataError):
        parse_cbbi_history({"Price": {}}, fetched_at=NOW)


def test_parse_cbbi_history_rejects_empty_valid_history():
    with pytest.raises(CBBIDataError):
        parse_cbbi_history(
            {"Confidence": {"invalid": 0.5}},
            fetched_at=NOW,
        )


def test_parse_cbbi_history_requires_timezone():
    with pytest.raises(CBBIDataError):
        parse_cbbi_history(
            {"Confidence": {"1765756800": 0.5}},
            fetched_at=datetime(2026, 12, 15),
        )


def test_parse_cbbi_history_marks_old_data_stale():
    result = parse_cbbi_history(
        {"Confidence": {"1309132800": 0.5}},
        fetched_at=NOW,
    )

    assert result["freshness"] == "stale"

def test_analyze_cycle_with_cbbi_uses_fresh_verified_value():
    from src.research.cbbi import analyze_cycle_with_cbbi

    cbbi_result = {
        "status": "success",
        "freshness": "fresh",
        "latest_value": 57.0,
        "latest_date": "2026-12-15T00:00:00+00:00",
        "source": "ColinTalksCrypto",
        "source_url": "https://colintalkscrypto.com/cbbi/data/latest.json",
    }

    result = analyze_cycle_with_cbbi(
        {"price": 100, "ma20": 105, "ma50": 100, "ma200": 90},
        cbbi_result,
    )

    assert result["status"] == "success"
    assert result["indicators"]["cbbi"] == 57.0
    assert result["indicators"]["cbbi_zone"] == "mid_cycle"
    assert result["cbbi_data_quality"]["source"] == "ColinTalksCrypto"
    assert result["cbbi_data_quality"]["freshness"] == "fresh"


def test_analyze_cycle_with_cbbi_rejects_stale_data():
    from src.research.cbbi import analyze_cycle_with_cbbi

    with pytest.raises(CBBIDataError, match="stale"):
        analyze_cycle_with_cbbi(
            {},
            {
                "status": "success",
                "freshness": "stale",
                "latest_value": 57.0,
            },
        )


def test_analyze_cycle_with_cbbi_rejects_unsuccessful_data():
    from src.research.cbbi import analyze_cycle_with_cbbi

    with pytest.raises(CBBIDataError, match="not successful"):
        analyze_cycle_with_cbbi(
            {},
            {
                "status": "error",
                "freshness": "fresh",
                "latest_value": 57.0,
            },
        )


@pytest.mark.parametrize("value", [None, -0.1, 100.1, float("nan"), True])
def test_analyze_cycle_with_cbbi_rejects_invalid_values(value):
    from src.research.cbbi import analyze_cycle_with_cbbi

    with pytest.raises(CBBIDataError, match="Invalid CBBI value"):
        analyze_cycle_with_cbbi(
            {},
            {
                "status": "success",
                "freshness": "fresh",
                "latest_value": value,
            },
        )

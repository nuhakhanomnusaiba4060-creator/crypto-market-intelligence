
import pytest

from src.research.etf import (
    analyze_etf_market,
    analyze_etf_record,
)


def make_record(**overrides):
    record = {
        "asset": "BTC",
        "provider": "Test Provider",
        "observed_at": "2026-12-14T00:00:00Z",
        "net_flow_usd": 100_000_000,
        "inflow_usd": 150_000_000,
        "outflow_usd": 50_000_000,
        "aum_usd": 10_000_000_000,
        "holdings": 100_000,
        "source_verified": True,
    }
    record.update(overrides)
    return record


def test_analyze_positive_etf_flow():
    result = analyze_etf_record(make_record())

    assert result["asset"] == "BTC"
    assert result["net_flow_usd"] == 100_000_000
    assert result["flow_status"] == "NET_INFLOW"
    assert result["data_complete"] is True
    assert result["source_verified"] is True


def test_analyze_negative_etf_flow():
    result = analyze_etf_record(
        make_record(net_flow_usd=-50_000_000)
    )

    assert result["flow_status"] == "NET_OUTFLOW"


def test_analyze_neutral_etf_flow():
    result = analyze_etf_record(
        make_record(net_flow_usd=0)
    )

    assert result["flow_status"] == "NEUTRAL"


def test_calculate_net_flow_from_inflow_and_outflow():
    result = analyze_etf_record(
        make_record(
            net_flow_usd=None,
            inflow_usd=200,
            outflow_usd=75,
        )
    )

    assert result["net_flow_usd"] == 125
    assert result["flow_status"] == "NET_INFLOW"


def test_missing_flow_returns_unknown():
    result = analyze_etf_record(
        make_record(
            net_flow_usd=None,
            inflow_usd=None,
            outflow_usd=None,
        )
    )

    assert result["net_flow_usd"] is None
    assert result["flow_status"] == "UNKNOWN"
    assert result["data_complete"] is False


def test_incomplete_inflow_outflow_is_rejected():
    with pytest.raises(ValueError):
        analyze_etf_record(
            make_record(
                net_flow_usd=None,
                inflow_usd=100,
                outflow_usd=None,
            )
        )


@pytest.mark.parametrize("asset", ["SOL", "BNB", "", None])
def test_unsupported_asset_is_rejected(asset):
    with pytest.raises(ValueError):
        analyze_etf_record(make_record(asset=asset))


def test_missing_provider_is_rejected():
    with pytest.raises(ValueError):
        analyze_etf_record(make_record(provider=""))


def test_missing_timestamp_is_rejected():
    with pytest.raises(ValueError):
        analyze_etf_record(make_record(observed_at=None))


@pytest.mark.parametrize(
    "field",
    ["inflow_usd", "outflow_usd", "aum_usd", "holdings"],
)
def test_negative_values_are_rejected(field):
    with pytest.raises(ValueError):
        analyze_etf_record(make_record(**{field: -1}))


def test_invalid_numeric_flow_is_not_treated_as_valid():
    result = analyze_etf_record(
        make_record(
            net_flow_usd="invalid",
            inflow_usd=None,
            outflow_usd=None,
        )
    )

    assert result["net_flow_usd"] is None
    assert result["flow_status"] == "UNKNOWN"


def test_btc_and_eth_market_summary():
    records = [
        make_record(
            asset="BTC",
            net_flow_usd=100,
        ),
        make_record(
            asset="BTC",
            net_flow_usd=-25,
            provider="Another Provider",
        ),
        make_record(
            asset="ETH",
            net_flow_usd=50,
        ),
    ]

    result = analyze_etf_market(records)

    assert result["total_records"] == 3
    assert result["asset_count"] == 2

    assert result["btc"]["net_flow_usd"] == 75
    assert result["btc"]["demand_status"] == "POSITIVE"

    assert result["eth"]["net_flow_usd"] == 50
    assert result["eth"]["demand_status"] == "POSITIVE"


def test_empty_market_data_returns_insufficient_data():
    result = analyze_etf_market([])

    assert result["total_records"] == 0
    assert result["asset_count"] == 0
    assert result["data_status"] == "INSUFFICIENT_DATA"
    assert result["btc"]["demand_status"] == "UNKNOWN"
    assert result["eth"]["demand_status"] == "UNKNOWN"


def test_unverified_source_is_not_marked_verified():
    result = analyze_etf_record(
        make_record(source_verified=False)
    )

    assert result["source_verified"] is False


def test_invalid_record_type_is_rejected():
    with pytest.raises(TypeError):
        analyze_etf_record("invalid")


def test_invalid_market_records_type_is_rejected():
    with pytest.raises(TypeError):
        analyze_etf_market("invalid")

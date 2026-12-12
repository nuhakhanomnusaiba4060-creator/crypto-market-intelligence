
from datetime import timezone

import httpx
import pytest

from src.data_sources.defillama.client import (
    DeFiLlamaAPIError,
    DeFiLlamaClient,
)
from src.data_sources.defillama.collector import (
    DeFiLlamaCollector,
)


def make_client(handler):
    transport = httpx.MockTransport(handler)
    return DeFiLlamaClient(
        max_retries=0,
        transport=transport,
    )


def test_client_uses_free_api_host():
    def handler(request):
        assert request.url.host == "api.llama.fi"
        return httpx.Response(200, json=[{"name": "Ethereum"}])

    with make_client(handler) as client:
        result = client.get_json(
            "/v2/chains",
            expected_type=list,
        )

    assert result[0]["name"] == "Ethereum"


def test_stablecoin_uses_free_stablecoin_host():
    def handler(request):
        assert request.url.host == "stablecoins.llama.fi"
        return httpx.Response(200, json={"peggedAssets": [1]})

    with make_client(handler) as client:
        result = client.get_json(
            "/stablecoins",
            stablecoin=True,
            expected_type=dict,
        )

    assert result["peggedAssets"] == [1]


def test_paid_endpoint_response_is_not_silently_accepted():
    def handler(request):
        return httpx.Response(402, json={"error": "Paid plan"})

    with make_client(handler) as client:
        with pytest.raises(DeFiLlamaAPIError) as error:
            client.get_json("/test")

    assert error.value.status_code == 402


def test_rate_limit_is_reported():
    def handler(request):
        return httpx.Response(429)

    with make_client(handler) as client:
        with pytest.raises(DeFiLlamaAPIError) as error:
            client.get_json("/test")

    assert error.value.status_code == 429


def test_invalid_json_structure_is_rejected():
    def handler(request):
        return httpx.Response(200, json={"unexpected": True})

    with make_client(handler) as client:
        with pytest.raises(DeFiLlamaAPIError):
            client.get_json(
                "/v2/chains",
                expected_type=list,
            )


def test_empty_dataset_is_rejected():
    def handler(request):
        return httpx.Response(200, json=[])

    with make_client(handler) as client:
        with pytest.raises(DeFiLlamaAPIError):
            client.get_json(
                "/v2/chains",
                expected_type=list,
            )


def test_collector_returns_dataset_metadata():
    def handler(request):
        responses = {
            "/protocols": [{"name": "Aave"}],
            "/v2/chains": [{"name": "Ethereum", "tvl": 100}],
            "/v2/historicalChainTvl": [[1700000000, 100]],
            "/stablecoins": {"peggedAssets": [{"name": "USDT"}]},
            "/stablecoincharts/all": [[1700000000, 100]],
            "/overview/dexs": {"total24h": 1000},
            "/overview/fees": {"total24h": 50},
            "/overview/revenue": {"total24h": 25},
        }

        if request.url.path not in responses:
            return httpx.Response(404)

        return httpx.Response(
            200,
            json=responses[request.url.path],
        )

    client = make_client(handler)

    with DeFiLlamaCollector(client) as collector:
        report = collector.collect_all()

    assert report.status == "SUCCESS"
    assert report.success_count == 8
    assert report.failure_count == 0

    assert "fees" in report.datasets
    assert "revenue" in report.datasets

    assert report.datasets["fees"].endpoint == "/overview/fees"
    assert report.datasets["revenue"].endpoint == "/overview/revenue"

    assert report.datasets["fees"].record_count == 1
    assert report.datasets["revenue"].record_count == 1

    assert (
        report.datasets["fees"].collected_at.tzinfo
        == timezone.utc
    )


def test_collector_reports_partial_failures():
    calls = []

    def handler(request):
        calls.append(request.url.path)

        if request.url.path == "/protocols":
            return httpx.Response(
                200,
                json=[{"name": "Aave"}],
            )

        return httpx.Response(500)

    client = make_client(handler)

    with DeFiLlamaCollector(client) as collector:
        report = collector.collect_all()

    assert report.status == "PARTIAL"
    assert report.success_count == 1
    assert report.failure_count == 7

    assert len(calls) == 8
    assert "/overview/fees" in calls
    assert "/overview/revenue" in calls

    assert report.datasets["protocol_tvl"].record_count == 1

    assert (
        report.datasets["protocol_tvl"].collected_at.tzinfo
        == timezone.utc
    )

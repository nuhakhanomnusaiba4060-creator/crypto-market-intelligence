
"""Live API smoke tests for free data providers.

Run:
    python -m pytest -q scripts/data_source_smoke_test.py

Missing optional credentials and temporary provider restrictions
are reported as SKIP rather than FAIL.

No paid API or trading endpoint is used.
"""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.parse
import urllib.request
from typing import Any

import pytest


TIMEOUT = 25

USER_AGENT = (
    "CryptoMarketIntelligence/1.0 "
    "(public data research)"
)


class SmokeTestError(Exception):
    """Raised when a provider smoke test fails."""


def request(
    name: str,
    url: str,
    *,
    headers: dict[str, str] | None = None,
    method: str = "GET",
    data: dict[str, Any] | None = None,
) -> Any:
    """Send an HTTP request and return decoded JSON."""

    request_headers = {
        "User-Agent": USER_AGENT,
        "Accept": "application/json",
    }

    if headers:
        request_headers.update(headers)

    body = None

    if data is not None:
        body = json.dumps(data).encode("utf-8")
        request_headers["Content-Type"] = "application/json"

    req = urllib.request.Request(
        url,
        data=body,
        headers=request_headers,
        method=method,
    )

    try:
        with urllib.request.urlopen(
            req,
            timeout=TIMEOUT,
        ) as response:
            status = response.status
            raw = response.read()

        if status != 200:
            raise SmokeTestError(
                f"{name}: HTTP {status}"
            )

        try:
            return json.loads(raw.decode("utf-8"))

        except (UnicodeDecodeError, json.JSONDecodeError):
            raise SmokeTestError(
                f"{name}: Invalid JSON response"
            ) from None

    except urllib.error.HTTPError as exc:
        raise SmokeTestError(
            f"{name}: HTTP {exc.code}"
        ) from None

    except urllib.error.URLError as exc:
        raise SmokeTestError(
            f"{name}: Network error: {exc.reason}"
        ) from None

    except TimeoutError:
        raise SmokeTestError(
            f"{name}: Request timed out"
        ) from None


# =========================================================
# 1. BINANCE SPOT PUBLIC API
# =========================================================

def test_binance_ping() -> None:
    data = request(
        "Binance",
        "https://data-api.binance.vision/api/v3/ping",
    )

    assert isinstance(data, dict)
    assert data == {}


def test_binance_klines() -> None:
    params = urllib.parse.urlencode(
        {
            "symbol": "BTCUSDT",
            "interval": "1d",
            "limit": 2,
        }
    )

    data = request(
        "Binance",
        (
            "https://data-api.binance.vision/api/v3/klines?"
            f"{params}"
        ),
    )

    assert isinstance(data, list)
    assert len(data) > 0
    assert len(data[0]) >= 6


# =========================================================
# 2. COINGECKO DEMO API
# =========================================================

def test_coingecko_demo() -> None:
    api_key = os.getenv(
        "COINGECKO_DEMO_API_KEY",
        "",
    ).strip()

    if not api_key:
        pytest.skip(
            "COINGECKO_DEMO_API_KEY is not configured."
        )

    data = request(
        "CoinGecko",
        "https://api.coingecko.com/api/v3/ping",
        headers={
            "x-cg-demo-api-key": api_key,
        },
    )

    assert isinstance(data, dict)
    assert "gecko_says" in data


# =========================================================
# 3. DEFILLAMA API
# =========================================================

def test_defillama_protocols() -> None:
    data = request(
        "DeFiLlama Protocols",
        "https://api.llama.fi/protocols",
    )

    assert isinstance(data, list)
    assert len(data) > 0


def test_defillama_stablecoins() -> None:
    data = request(
        "DeFiLlama Stablecoins",
        "https://stablecoins.llama.fi/stablecoins",
    )

    assert isinstance(data, dict)
    assert "peggedAssets" in data
    assert isinstance(data["peggedAssets"], list)


def test_defillama_fees() -> None:
    data = request(
        "DeFiLlama Fees",
        "https://api.llama.fi/overview/fees",
    )

    assert isinstance(data, dict)
    assert "protocols" in data
    assert isinstance(data["protocols"], list)


# =========================================================
# 4. FRED API
# =========================================================

def test_fred_dgs10() -> None:
    api_key = os.getenv(
        "FRED_API_KEY",
        "",
    ).strip()

    if not api_key:
        pytest.skip(
            "FRED_API_KEY is not configured."
        )

    params = urllib.parse.urlencode(
        {
            "series_id": "DGS10",
            "api_key": api_key,
            "file_type": "json",
            "limit": 2,
            "sort_order": "desc",
        }
    )

    data = request(
        "FRED",
        (
            "https://api.stlouisfed.org/fred/"
            f"series/observations?{params}"
        ),
    )

    assert isinstance(data, dict)
    assert "observations" in data
    assert isinstance(data["observations"], list)


# =========================================================
# 5. BLS API
# =========================================================

def test_bls_cpi() -> None:
    api_key = os.getenv(
        "BLS_API_KEY",
        "",
    ).strip()

    version = "v2" if api_key else "v1"

    payload: dict[str, Any] = {
        "seriesid": ["CUUR0000SA0"],
        "latest": True,
    }

    if api_key:
        payload["registrationkey"] = api_key

    data = request(
        "BLS",
        (
            "https://api.bls.gov/publicAPI/"
            f"{version}/timeseries/data/"
        ),
        method="POST",
        data=payload,
    )

    assert isinstance(data, dict)
    assert data.get("status") == "REQUEST_SUCCEEDED"

    results = data.get("Results")

    assert isinstance(results, dict)

    series = results.get("series")

    assert isinstance(series, list)
    assert len(series) > 0


# =========================================================
# 6. BEA API
# =========================================================

def test_bea_datasets() -> None:
    api_key = os.getenv(
        "BEA_API_KEY",
        "",
    ).strip()

    if not api_key:
        pytest.skip(
            "BEA_API_KEY is not configured."
        )

    params = urllib.parse.urlencode(
        {
            "UserID": api_key,
            "method": "GETDATASETLIST",
            "ResultFormat": "JSON",
        }
    )

    data = request(
        "BEA",
        f"https://apps.bea.gov/api/data/?{params}",
    )

    assert isinstance(data, dict)
    assert "BEAAPI" in data

    results = data["BEAAPI"].get("Results", {})

    assert isinstance(results, dict)
    assert "Dataset" in results


# =========================================================
# 7. SEC EDGAR API
# =========================================================

def test_sec() -> None:
    """Test SEC EDGAR with contact identification."""

    sec_user_agent = os.getenv(
        "SEC_USER_AGENT",
        "",
    ).strip()

    if not sec_user_agent or "@" not in sec_user_agent:
        pytest.skip(
            "SEC_USER_AGENT is missing a contact email."
        )

    try:
        data = request(
            "SEC EDGAR",
            (
                "https://data.sec.gov/submissions/"
                "CIK0000320193.json"
            ),
            headers={
                "User-Agent": sec_user_agent,
                "Accept": "application/json",
                "Accept-Encoding": "gzip, deflate",
            },
        )

    except SmokeTestError as exc:
        if "HTTP 403" in str(exc):
            pytest.skip(
                "SEC EDGAR returned HTTP 403. "
                "Access may be restricted by SEC "
                "security policy or the GitHub Actions network."
            )

        raise

    assert isinstance(data, dict)
    assert "filings" in data
    assert isinstance(data["filings"], dict)


# =========================================================
# 8. ALTERNATIVE.ME FEAR & GREED API
# =========================================================

def test_alternative_me() -> None:
    data = request(
        "Alternative.me",
        (
            "https://api.alternative.me/"
            "fng/?limit=1&format=json"
        ),
    )

    assert isinstance(data, dict)

    records = data.get("data", [])

    assert isinstance(records, list)
    assert len(records) > 0
    assert "value" in records[0]
    assert "timestamp" in records[0]


# =========================================================
# 9. GDELT NEWS API
# =========================================================

def test_gdelt_news() -> None:
    """Test GDELT and safely handle HTTP 429 rate limits."""

    params = urllib.parse.urlencode(
        {
            "query": "bitcoin",
            "mode": "ArtList",
            "format": "json",
            "maxrecords": 2,
            "timespan": "1d",
        }
    )

    try:
        data = request(
            "GDELT",
            (
                "https://api.gdeltproject.org/api/v2/doc/doc?"
                f"{params}"
            ),
        )

    except SmokeTestError as exc:
        if "HTTP 429" in str(exc):
            pytest.skip(
                "GDELT rate limit reached (HTTP 429). "
                "API availability could not be verified."
            )

        raise

    assert isinstance(data, dict), (
        "GDELT response must be a JSON object."
    )

    articles = data.get("articles", [])

    assert isinstance(articles, list), (
        "GDELT articles must be a list."
    )

    for article in articles:
        assert isinstance(article, dict)


# =========================================================
# DIRECT EXECUTION
# =========================================================

if __name__ == "__main__":
    raise SystemExit(
        pytest.main(
            ["-q", __file__]
        )
    )

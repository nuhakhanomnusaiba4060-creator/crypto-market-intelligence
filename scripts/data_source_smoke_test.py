
from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request
from typing import Any

import pytest


TIMEOUT = 25
MAX_GDELT_RETRIES = 1
DEFAULT_RETRY_WAIT = 30
MAX_RETRY_WAIT = 120

USER_AGENT = (
    "CryptoMarketIntelligence/1.0 "
    "(contact: nuhakhanomnusaiba4060@gmail.com)"
)


class SmokeTestError(Exception):
    """Raised when an external API smoke test fails."""


def request(
    name: str,
    url: str,
    *,
    headers: dict[str, str] | None = None,
    method: str = "GET",
    data: dict[str, Any] | None = None,
    retry_429: bool = False,
    max_retries: int = 1,
) -> Any:
    """Send an HTTP request with optional limited HTTP 429 retry."""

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

    attempts = max_retries + 1 if retry_429 else 1

    for attempt in range(attempts):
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

            except (
                UnicodeDecodeError,
                json.JSONDecodeError,
            ):
                raise SmokeTestError(
                    f"{name}: Invalid JSON response"
                ) from None

        except urllib.error.HTTPError as exc:
            if (
                exc.code == 429
                and attempt < attempts - 1
            ):
                retry_after = exc.headers.get(
                    "Retry-After"
                )

                try:
                    wait_seconds = min(
                        max(float(retry_after), 1),
                        MAX_RETRY_WAIT,
                    )
                except (TypeError, ValueError):
                    wait_seconds = DEFAULT_RETRY_WAIT

                time.sleep(wait_seconds)
                continue

            raise SmokeTestError(
                f"{name}: HTTP {exc.code}"
            ) from None

        except urllib.error.URLError as exc:
            raise SmokeTestError(
                f"{name}: Connection error: {exc.reason}"
            ) from None

        except TimeoutError:
            raise SmokeTestError(
                f"{name}: Request timed out"
            ) from None

    raise SmokeTestError(
        f"{name}: Request failed after retries"
    )


def test_binance_ping() -> None:
    """Test Binance public API connectivity."""

    data = request(
        "Binance Ping",
        "https://data-api.binance.vision/api/v3/ping",
    )

    assert data == {}


def test_binance_klines() -> None:
    """Test Binance Spot market candle data."""

    data = request(
        "Binance Klines",
        (
            "https://data-api.binance.vision/api/v3/klines"
            "?symbol=BTCUSDT&interval=1d&limit=2"
        ),
    )

    assert isinstance(data, list)
    assert len(data) > 0
    assert len(data[0]) >= 6


def test_coingecko_demo() -> None:
    """Test CoinGecko Demo API."""

    api_key = os.getenv(
        "COINGECKO_DEMO_API_KEY",
        "",
    ).strip()

    if not api_key:
        pytest.skip(
            "COINGECKO_DEMO_API_KEY is not configured."
        )

    data = request(
        "CoinGecko Demo",
        (
            "https://api.coingecko.com/api/v3/simple/price"
            "?ids=bitcoin&vs_currencies=usd"
        ),
        headers={
            "x-cg-demo-api-key": api_key,
        },
    )

    assert "bitcoin" in data
    assert "usd" in data["bitcoin"]


def test_defillama_protocols() -> None:
    """Test DeFiLlama protocol endpoint."""

    data = request(
        "DeFiLlama Protocols",
        "https://api.llama.fi/protocols",
    )

    assert isinstance(data, list)
    assert len(data) > 0
    assert "name" in data[0]


def test_defillama_stablecoins() -> None:
    """Test DeFiLlama stablecoin endpoint."""

    data = request(
        "DeFiLlama Stablecoins",
        "https://stablecoins.llama.fi/stablecoins",
    )

    assert isinstance(data, dict)
    assert "peggedAssets" in data
    assert isinstance(data["peggedAssets"], list)


def test_defillama_fees() -> None:
    """Test DeFiLlama fees endpoint."""

    data = request(
        "DeFiLlama Fees",
        (
            "https://api.llama.fi/overview/fees"
            "?excludeTotalDataChart=true"
            "&excludeTotalDataChartBreakdown=true"
        ),
    )

    assert isinstance(data, dict)
    assert "totalDataChart" not in data or isinstance(
        data["totalDataChart"],
        list,
    )


def test_fred_dgs10() -> None:
    """Test FRED 10-year Treasury yield series."""

    api_key = os.getenv(
        "FRED_API_KEY",
        "",
    ).strip()

    if not api_key:
        pytest.skip(
            "FRED_API_KEY is not configured."
        )

    url = (
        "https://api.stlouisfed.org/fred/series/observations"
        "?series_id=DGS10"
        "&file_type=json"
        "&sort_order=desc"
        "&limit=5"
        f"&api_key={api_key}"
    )

    data = request(
        "FRED DGS10",
        url,
    )

    assert "observations" in data
    assert isinstance(data["observations"], list)


def test_bls_cpi() -> None:
    """Test BLS Consumer Price Index endpoint."""

    api_key = os.getenv(
        "BLS_API_KEY",
        "",
    ).strip()

    payload: dict[str, Any] = {
        "seriesid": ["CUUR0000SA0"],
        "startyear": "2025",
        "endyear": "2026",
    }

    if api_key:
        payload["registrationKey"] = api_key

    data = request(
        "BLS CPI",
        "https://api.bls.gov/publicAPI/v2/timeseries/data/",
        method="POST",
        data=payload,
    )

    assert data.get("status") == "REQUEST_SUCCEEDED"
    assert isinstance(
        data.get("Results", {}).get("series"),
        list,
    )


def test_bea_datasets() -> None:
    """Test BEA API dataset discovery."""

    api_key = os.getenv(
        "BEA_API_KEY",
        "",
    ).strip()

    if not api_key:
        pytest.skip(
            "BEA_API_KEY is not configured."
        )

    url = (
        "https://apps.bea.gov/api/data/"
        "?method=GetDatasetList"
        "&ResultFormat=JSON"
        f"&UserID={api_key}"
    )

    data = request(
        "BEA Datasets",
        url,
    )

    result = data.get("BEAAPI", {}).get(
        "Results",
        {},
    )

    assert "Dataset" in result
    assert isinstance(result["Dataset"], list)


def test_sec() -> None:
    """Test SEC EDGAR submissions endpoint."""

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
            },
        )

    except SmokeTestError as exc:
        if "HTTP 403" in str(exc):
            pytest.skip(
                "SEC EDGAR denied the GitHub Actions IP (HTTP 403)."
            )

        raise

    assert data.get("cik") == "0000320193"
    assert "filings" in data
    assert isinstance(data["filings"], dict)


def test_alternative_me() -> None:
    """Test Alternative.me Fear and Greed API."""

    data = request(
        "Alternative.me",
        (
            "https://api.alternative.me/fng/"
            "?limit=1&format=json"
        ),
    )

    assert "data" in data
    assert isinstance(data["data"], list)
    assert len(data["data"]) > 0
    assert "value" in data["data"][0]


def test_gdelt_news() -> None:
    """Test GDELT news API with limited rate-limit retry."""

    url = (
        "https://api.gdeltproject.org/api/v2/doc/doc"
        "?query=Bitcoin"
        "&mode=ArtList"
        "&format=json"
        "&maxrecords=5"
        "&timespan=1d"
    )

    try:
        data = request(
            "GDELT News",
            url,
            retry_429=True,
            max_retries=MAX_GDELT_RETRIES,
        )

    except SmokeTestError as exc:
        if "HTTP 429" in str(exc):
            pytest.skip(
                "GDELT rate limit persists after one retry."
            )

        raise

    assert isinstance(data, dict)
    assert "articles" in data
    assert isinstance(data["articles"], list)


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

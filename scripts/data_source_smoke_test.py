
"""Public provider API smoke tests.

No paid APIs are used.
Missing optional credentials produce SKIP, not FAIL.
Secrets are never printed.
"""

from __future__ import annotations

import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from typing import Any

TIMEOUT = 20
USER_AGENT = (
    "CryptoMarketIntelligence/1.0 "
    "(public data research; GitHub Actions)"
)

results: list[tuple[str, str, str]] = []


class SmokeTestError(Exception):
    pass


def request(
    name: str,
    url: str,
    *,
    headers: dict[str, str] | None = None,
    method: str = "GET",
    data: dict[str, Any] | None = None,
) -> Any:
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
        with urllib.request.urlopen(req, timeout=TIMEOUT) as response:
            status = response.status
            raw = response.read()

        if status != 200:
            raise SmokeTestError(f"HTTP {status}")

        try:
            return json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            raise SmokeTestError("Invalid JSON response")

    except urllib.error.HTTPError as exc:
        raise SmokeTestError(f"HTTP {exc.code}") from None
    except urllib.error.URLError as exc:
        reason = getattr(exc, "reason", "connection error")
        raise SmokeTestError(f"Connection error: {reason}") from None
    except TimeoutError:
        raise SmokeTestError("Request timed out") from None


def run_test(name: str, callback) -> None:
    try:
        callback()
        results.append((name, "PASS", "Request and response validated"))
    except SmokeTestError as exc:
        results.append((name, "FAIL", str(exc)))
    except Exception as exc:
        results.append(
            (name, "FAIL", f"Unexpected error: {type(exc).__name__}")
        )


def skip_test(name: str, reason: str) -> None:
    results.append((name, "SKIP", reason))


def test_binance() -> None:
    base = "https://data-api.binance.vision"

    ping = request("Binance", f"{base}/api/v3/ping")
    if not isinstance(ping, dict):
        raise SmokeTestError("Invalid ping response")

    klines = request(
        "Binance",
        f"{base}/api/v3/klines?"
        + urllib.parse.urlencode(
            {"symbol": "BTCUSDT", "interval": "1d", "limit": 2}
        ),
    )
    if not isinstance(klines, list) or not klines:
        raise SmokeTestError("No BTCUSDT historical candles returned")

    if len(klines[0]) < 6:
        raise SmokeTestError("Unexpected Kline schema")


def test_coingecko() -> None:
    key = os.getenv("COINGECKO_DEMO_API_KEY", "").strip()
    if not key:
        skip_test("CoinGecko Demo", "COINGECKO_DEMO_API_KEY not configured")
        return

    data = request(
        "CoinGecko",
        "https://api.coingecko.com/api/v3/ping",
        headers={"x-cg-demo-api-key": key},
    )
    if not isinstance(data, dict) or "gecko_says" not in data:
        raise SmokeTestError("Unexpected ping response")


def test_defillama() -> None:
    base = "https://api.llama.fi"

    protocols = request("DeFiLlama", f"{base}/protocols")
    if not isinstance(protocols, list) or not protocols:
        raise SmokeTestError("Protocol dataset is empty")

    stablecoins = request(
        "DeFiLlama",
        "https://stablecoins.llama.fi/stablecoins",
    )
    if not isinstance(stablecoins, dict):
        raise SmokeTestError("Invalid stablecoin response")

    fees = request(
        "DeFiLlama",
        "https://api.llama.fi/overview/fees",
    )
    if not isinstance(fees, dict):
        raise SmokeTestError("Invalid fees response")


def test_fred() -> None:
    key = os.getenv("FRED_API_KEY", "").strip()
    if not key:
        skip_test("FRED", "FRED_API_KEY not configured")
        return

    params = urllib.parse.urlencode({
        "series_id": "DGS10",
        "api_key": key,
        "file_type": "json",
        "limit": 2,
        "sort_order": "desc",
    })
    data = request(
        "FRED",
        f"https://api.stlouisfed.org/fred/series/observations?{params}",
    )

    if not isinstance(data, dict):
        raise SmokeTestError("Invalid response")
    if not isinstance(data.get("observations"), list):
        raise SmokeTestError("Observations field missing")


def test_bls() -> None:
    key = os.getenv("BLS_API_KEY", "").strip()
    version = "v2" if key else "v1"

    payload: dict[str, Any] = {
        "seriesid": ["CUUR0000SA0"],
        "latest": True,
    }
    if key:
        payload["registrationkey"] = key

    data = request(
        "BLS",
        f"https://api.bls.gov/publicAPI/{version}/timeseries/data/",
        method="POST",
        data=payload,
    )

    if not isinstance(data, dict):
        raise SmokeTestError("Invalid response")
    if data.get("status") != "REQUEST_SUCCEEDED":
        raise SmokeTestError("BLS did not report REQUEST_SUCCEEDED")
    if not data.get("Results", {}).get("series"):
        raise SmokeTestError("CPI series missing")


def test_bea() -> None:
    key = os.getenv("BEA_API_KEY", "").strip()
    if not key:
        skip_test("BEA", "BEA_API_KEY not configured")
        return

    params = urllib.parse.urlencode({
        "UserID": key,
        "method": "GETDATASETLIST",
        "ResultFormat": "JSON",
    })
    data = request(
        "BEA",
        f"https://apps.bea.gov/api/data/?{params}",
    )

    if not isinstance(data, dict):
        raise SmokeTestError("Invalid response")
    if "BEAAPI" not in data:
        raise SmokeTestError("BEAAPI response field missing")

    result = data["BEAAPI"].get("Results", {})
    if not result:
        raise SmokeTestError("BEA dataset list missing")


def test_sec() -> None:
    data = request(
        "SEC EDGAR",
        "https://data.sec.gov/submissions/CIK0000320193.json",
    )

    if not isinstance(data, dict):
        raise SmokeTestError("Invalid submissions response")
    if not isinstance(data.get("filings"), dict):
        raise SmokeTestError("Filings field missing")


def test_alternative_me() -> None:
    data = request(
        "Alternative.me",
        "https://api.alternative.me/fng/?limit=1&format=json",
    )

    if not isinstance(data, dict):
        raise SmokeTestError("Invalid response")
    if not data.get("data"):
        raise SmokeTestError("Fear and Greed data missing")

    item = data["data"][0]
    if "value" not in item or "timestamp" not in item:
        raise SmokeTestError("Unexpected Fear and Greed schema")


def test_gdelt() -> None:
    params = urllib.parse.urlencode({
        "query": "bitcoin",
        "mode": "ArtList",
        "format": "json",
        "maxrecords": 2,
        "timespan": "1d",
    })
    data = request(
        "GDELT",
        f"https://api.gdeltproject.org/api/v2/doc/doc?{params}",
    )

    if not isinstance(data, dict):
        raise SmokeTestError("Invalid news response")
    if "articles" not in data:
        raise SmokeTestError("Articles field missing")


def main() -> int:
    tests = [
        ("Binance Spot", test_binance),
        ("CoinGecko Demo", test_coingecko),
        ("DeFiLlama", test_defillama),
        ("FRED", test_fred),
        ("BLS", test_bls),
        ("BEA", test_bea),
        ("SEC EDGAR", test_sec),
        ("Alternative.me", test_alternative_me),
        ("GDELT", test_gdelt),
    ]

    for name, callback in tests:
        run_test(name, callback)

    print("\nDATA SOURCE API SMOKE TEST RESULTS")
    print("=" * 65)

    for name, status, detail in results:
        print(f"{status:5} | {name:20} | {detail}")

    passed = sum(status == "PASS" for _, status, _ in results)
    failed = sum(status == "FAIL" for _, status, _ in results)
    skipped = sum(status == "SKIP" for _, status, _ in results)

    print("=" * 65)
    print(f"PASS: {passed} | FAIL: {failed} | SKIP: {skipped}")

    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())

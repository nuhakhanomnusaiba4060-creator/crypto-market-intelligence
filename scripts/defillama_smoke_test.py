from __future__ import annotations

import json
import sys
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

TIMEOUT_SECONDS = 20
MAX_RETRIES = 2

ENDPOINTS = [
    {
        "name": "Protocols",
        "url": "https://api.llama.fi/protocols",
        "expected": list,
    },
    {
        "name": "Chains",
        "url": "https://api.llama.fi/v2/chains",
        "expected": list,
    },
    {
        "name": "Historical Chain TVL",
        "url": "https://api.llama.fi/v2/historicalChainTvl",
        "expected": list,
    },
    {
        "name": "Stablecoins",
        "url": "https://stablecoins.llama.fi/stablecoins",
        "expected": dict,
    },
    {
        "name": "Stablecoin Charts",
        "url": "https://stablecoins.llama.fi/stablecoincharts/all",
        "expected": list,
    },
    {
        "name": "DEX Overview",
        "url": "https://api.llama.fi/overview/dexs",
        "expected": dict,
    },
    {
        "name": "Fees Overview",
        "url": "https://api.llama.fi/overview/fees",
        "expected": dict,
    },
]

def check_endpoint(endpoint: dict) -> tuple[bool, str]:
    request = Request(
        endpoint["url"],
        headers={
            "User-Agent": "CryptoMarketIntelligence/1.0",
            "Accept": "application/json",
        },
        method="GET",
    )

    for attempt in range(MAX_RETRIES + 1):
        try:
            with urlopen(
                request,
                timeout=TIMEOUT_SECONDS,
            ) as response:
                status = response.status
                content_type = response.headers.get(
                    "Content-Type", ""
                )
                raw = response.read()

            if status != 200:
                return False, f"HTTP {status}"

            if not raw:
                return False, "Empty response"

            try:
                data = json.loads(raw.decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError):
                return False, "Invalid JSON"

            if not isinstance(data, endpoint["expected"]):
                actual = type(data).__name__
                expected = endpoint["expected"].__name__
                return False, (
                    f"Unexpected JSON type: {actual}; "
                    f"expected {expected}"
                )

            if isinstance(data, (list, dict)) and not data:
                return False, "Valid JSON but empty dataset"

            return True, (
                f"HTTP {status}; JSON valid; "
                f"type={type(data).__name__}; "
                f"content-type={content_type or 'unknown'}"
            )

        except HTTPError as exc:
            if exc.code == 429:
                return False, (
                    "HTTP 429: Free API rate limit reached"
                )
            if exc.code == 402:
                return False, (
                    "HTTP 402: Endpoint requires API plan"
                )
            if exc.code in (500, 502, 503, 504):
                if attempt < MAX_RETRIES:
                    time.sleep(2 ** attempt)
                    continue
            return False, f"HTTP {exc.code}: {exc.reason}"

        except (TimeoutError, URLError, OSError) as exc:
            if attempt < MAX_RETRIES:
                time.sleep(2 ** attempt)
                continue
            return False, f"Connection error: {exc}"

    return False, "Retry limit exceeded"

def main() -> int:
    print("=" * 65)
    print("DeFiLlama FREE API SMOKE TEST")
    print("Paid API: NOT USED")
    print("API Key: NOT REQUIRED")
    print("=" * 65)

    passed = 0
    failed = 0

    for endpoint in ENDPOINTS:
        ok, message = check_endpoint(endpoint)

        if ok:
            passed += 1
            status = "PASS"
        else:
            failed += 1
            status = "FAIL"

        print(f"[{status}] {endpoint['name']}: {message}")

    total = passed + failed

    print("-" * 65)
    print(f"Total: {total}")
    print(f"Passed: {passed}")
    print(f"Failed: {failed}")
    print("-" * 65)

    if failed:
        print("RESULT: FAILED")
        return 1

    print("RESULT: SUCCESS")
    return 0

if __name__ == "__main__":
    sys.exit(main())

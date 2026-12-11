from __future__ import annotations

import time
from typing import Any

import httpx


FREE_API_BASE_URL = "https://api.llama.fi"
FREE_STABLECOIN_BASE_URL = "https://stablecoins.llama.fi"


class DeFiLlamaAPIError(Exception):
    """Raised when a DeFiLlama API request fails."""

    def __init__(
        self,
        message: str,
        status_code: int | None = None,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code


class DeFiLlamaClient:
    """HTTP client restricted to DeFiLlama public free endpoints."""

    def __init__(
        self,
        timeout: float = 20.0,
        max_retries: int = 2,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self.timeout = timeout
        self.max_retries = max_retries

        self._client = httpx.Client(
            timeout=timeout,
            transport=transport,
            headers={
                "Accept": "application/json",
                "User-Agent": "CryptoMarketIntelligence/1.0",
            },
        )

    def close(self) -> None:
        self._client.close()

    def __enter__(self) -> "DeFiLlamaClient":
        return self

    def __exit__(self, *args: Any) -> None:
        self.close()

    def get_json(
        self,
        path: str,
        *,
        stablecoin: bool = False,
        params: dict[str, Any] | None = None,
        expected_type: type = dict,
    ) -> Any:
        if not path.startswith("/") or ".." in path:
            raise ValueError("Invalid API endpoint path")

        base_url = (
            FREE_STABLECOIN_BASE_URL
            if stablecoin
            else FREE_API_BASE_URL
        )

        url = f"{base_url}{path}"

        for attempt in range(self.max_retries + 1):
            try:
                response = self._client.get(
                    url,
                    params=params,
                )

                if response.status_code == 429:
                    raise DeFiLlamaAPIError(
                        "Free API rate limit reached (HTTP 429)",
                        429,
                    )

                if response.status_code == 402:
                    raise DeFiLlamaAPIError(
                        "Endpoint requires a paid API plan (HTTP 402)",
                        402,
                    )

                if response.status_code >= 500:
                    if attempt < self.max_retries:
                        time.sleep(2 ** attempt)
                        continue

                response.raise_for_status()

                try:
                    data = response.json()
                except ValueError as exc:
                    raise DeFiLlamaAPIError(
                        "API returned invalid JSON",
                        response.status_code,
                    ) from exc

                if not isinstance(data, expected_type):
                    raise DeFiLlamaAPIError(
                        "Unexpected JSON structure: "
                        f"expected {expected_type.__name__}, "
                        f"got {type(data).__name__}",
                        response.status_code,
                    )

                if not data:
                    raise DeFiLlamaAPIError(
                        "API returned an empty dataset",
                        response.status_code,
                    )

                return data

            except DeFiLlamaAPIError:
                raise

            except httpx.HTTPStatusError as exc:
                raise DeFiLlamaAPIError(
                    f"HTTP error: {exc.response.status_code}",
                    exc.response.status_code,
                ) from exc

            except httpx.TimeoutException as exc:
                if attempt < self.max_retries:
                    time.sleep(2 ** attempt)
                    continue
                raise DeFiLlamaAPIError(
                    "API request timed out"
                ) from exc

            except httpx.RequestError as exc:
                if attempt < self.max_retries:
                    time.sleep(2 ** attempt)
                    continue
                raise DeFiLlamaAPIError(
                    f"Network request failed: {exc}"
                ) from exc

        raise DeFiLlamaAPIError("Retry limit exceeded")

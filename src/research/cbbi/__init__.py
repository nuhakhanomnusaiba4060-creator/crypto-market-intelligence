
"""Verified CBBI history ingestion."""

from __future__ import annotations

import json
import math
from datetime import datetime, timedelta, timezone
from typing import Any
from urllib.request import Request, urlopen
from urllib.error import URLError

CBBI_SOURCE_URL = "https://colintalkscrypto.com/cbbi/data/latest.json"
CBBI_DATA_KEY = "Confidence"
ENGINE_VERSION = "1.1.0"


class CBBIDataError(ValueError):
    pass


def _number(value: Any) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        result = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    return result if math.isfinite(result) else None


def parse_cbbi_history(
    payload: dict[str, Any],
    fetched_at: datetime | None = None,
) -> dict[str, Any]:

    if not isinstance(payload, dict):
        raise CBBIDataError("Invalid CBBI response")

    series = payload.get(CBBI_DATA_KEY)

    if not isinstance(series, dict) or not series:
        raise CBBIDataError("CBBI Confidence series missing")

    now = fetched_at or datetime.now(timezone.utc)

    if now.tzinfo is None:
        raise CBBIDataError("fetched_at must be timezone-aware")

    history = []

    for timestamp, raw_value in series.items():
        try:
            ts = int(timestamp)
        except (TypeError, ValueError, OverflowError):
            continue

        value = _number(raw_value)

        if value is None or not 0 <= value <= 1:
            continue

        observed = datetime.fromtimestamp(
            ts, tz=timezone.utc
        )

        if observed > now + timedelta(days=1):
            continue

        history.append({
            "timestamp": ts,
            "date": observed.isoformat(),
            "value": round(value * 100, 4),
        })

    history.sort(key=lambda item: item["timestamp"])

    if not history:
        raise CBBIDataError("No valid CBBI observations")

    latest = history[-1]

    latest_at = datetime.fromtimestamp(
        latest["timestamp"], tz=timezone.utc
    )

    freshness = (
        "fresh"
        if now - latest_at <= timedelta(days=3)
        else "stale"
    )

    return {
        "status": "success",
        "engine_version": ENGINE_VERSION,
        "index": "CBBI",
        "latest_value": latest["value"],
        "latest_date": latest["date"],
        "freshness": freshness,
        "observation_count": len(history),
        "history": history,
        "source": "ColinTalksCrypto",
        "source_url": CBBI_SOURCE_URL,
        "fetched_at": now.isoformat(),
        "limitations": [
            "CBBI is not a price prediction.",
            "Historical values may be revised.",
            "Stale data must not be presented as live.",
        ],
    }


def fetch_cbbi_history(
    timeout: float = 20.0,
) -> dict[str, Any]:

    if timeout <= 0:
        raise CBBIDataError("Invalid timeout")

    request = Request(
        CBBI_SOURCE_URL,
        headers={
            "Accept": "application/json",
            "User-Agent": "crypto-market-intelligence/1.0",
        },
    )

    try:
        with urlopen(request, timeout=timeout) as response:
            if response.status != 200:
                raise CBBIDataError(
                    f"HTTP {response.status}"
                )
            payload = json.loads(
                response.read().decode("utf-8")
            )

    except CBBIDataError:
        raise
    except (
        URLError,
        TimeoutError,
        OSError,
        UnicodeDecodeError,
        json.JSONDecodeError,
    ) as exc:
        raise CBBIDataError(str(exc)) from exc

    return parse_cbbi_history(payload)
def analyze_cycle_with_cbbi(
    metrics: dict[str, Any],
    cbbi_result: dict[str, Any],
) -> dict[str, Any]:
    """Run cycle analysis using only fresh, validated CBBI data."""

    if not isinstance(cbbi_result, dict):
        raise CBBIDataError("Invalid CBBI result")

    if cbbi_result.get("status") != "success":
        raise CBBIDataError("CBBI data is not successful")

    if cbbi_result.get("freshness") != "fresh":
        raise CBBIDataError("CBBI data is stale")

    value = _number(cbbi_result.get("latest_value"))

    if value is None or not 0 <= value <= 100:
        raise CBBIDataError("Invalid CBBI value")

    from src.research.cycle import analyze_cycle

    result = analyze_cycle(metrics, cbbi=value)

    result["cbbi_data_quality"] = {
        "source": cbbi_result.get("source"),
        "source_url": cbbi_result.get("source_url"),
        "latest_date": cbbi_result.get("latest_date"),
        "freshness": cbbi_result.get("freshness"),
        "value": value,
    }

    return result


__all__ = [
    "CBBIDataError",
    "parse_cbbi_history",
    "fetch_cbbi_history",
    "analyze_cycle_with_cbbi",
]

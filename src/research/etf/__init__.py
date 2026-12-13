
"""BTC and ETH ETF and institutional flow intelligence."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import datetime
from math import isfinite
from typing import Any


SUPPORTED_ASSETS = {"BTC", "ETH"}


def _number(value: Any) -> float | None:
    if value is None or isinstance(value, bool):
        return None

    try:
        result = float(value)
        return result if isfinite(result) else None
    except (TypeError, ValueError, OverflowError):
        return None


def analyze_etf_record(
    record: Mapping[str, Any],
) -> dict[str, Any]:
    """Validate and analyze one ETF observation."""

    if not isinstance(record, Mapping):
        raise TypeError("ETF record must be a mapping.")

    asset = str(record.get("asset") or "").strip().upper()

    if asset not in SUPPORTED_ASSETS:
        raise ValueError("Only BTC and ETH ETF records are supported.")

    provider = str(record.get("provider") or "").strip()
    if not provider:
        raise ValueError("ETF data provider is required.")

    observed_at = record.get("observed_at")
    if isinstance(observed_at, datetime):
        timestamp = observed_at.isoformat()
    elif isinstance(observed_at, str) and observed_at.strip():
        timestamp = observed_at.strip()
    else:
        raise ValueError("A valid observation timestamp is required.")

    net_flow = _number(record.get("net_flow_usd"))
    inflow = _number(record.get("inflow_usd"))
    outflow = _number(record.get("outflow_usd"))
    aum = _number(record.get("aum_usd"))
    holdings = _number(record.get("holdings"))

    if any(
        value is not None and value < 0
        for value in (inflow, outflow, aum, holdings)
    ):
        raise ValueError("Inflow, outflow, AUM and holdings cannot be negative.")

    if net_flow is None and (inflow is not None or outflow is not None):
        if inflow is None or outflow is None:
            raise ValueError(
                "Both inflow and outflow are required to calculate net flow."
            )
        net_flow = inflow - outflow

    flow_status = "UNKNOWN"

    if net_flow is not None:
        if net_flow > 0:
            flow_status = "NET_INFLOW"
        elif net_flow < 0:
            flow_status = "NET_OUTFLOW"
        else:
            flow_status = "NEUTRAL"

    return {
        "asset": asset,
        "provider": provider,
        "observed_at": timestamp,
        "net_flow_usd": net_flow,
        "inflow_usd": inflow,
        "outflow_usd": outflow,
        "aum_usd": aum,
        "holdings": holdings,
        "flow_status": flow_status,
        "data_complete": net_flow is not None,
        "source_verified": bool(record.get("source_verified", False)),
    }


def analyze_etf_market(
    records: Sequence[Mapping[str, Any]],
) -> dict[str, Any]:
    """Summarize supplied BTC and ETH ETF observations."""

    if isinstance(records, (str, bytes)):
        raise TypeError("ETF records must be a sequence of mappings.")

    analyzed = [analyze_etf_record(item) for item in records]

    summary: dict[str, Any] = {}

    for asset in sorted(SUPPORTED_ASSETS):
        selected = [
            item for item in analyzed
            if item["asset"] == asset
        ]

        known_flows = [
            item["net_flow_usd"]
            for item in selected
            if item["net_flow_usd"] is not None
        ]

        verified_count = sum(
            item["source_verified"] for item in selected
        )

        total_flow = sum(known_flows) if known_flows else None

        if total_flow is None:
            demand = "UNKNOWN"
        elif total_flow > 0:
            demand = "POSITIVE"
        elif total_flow < 0:
            demand = "NEGATIVE"
        else:
            demand = "NEUTRAL"

        summary[asset] = {
            "record_count": len(selected),
            "known_flow_count": len(known_flows),
            "verified_record_count": verified_count,
            "net_flow_usd": total_flow,
            "demand_status": demand,
            "latest_observation": (
                max(item["observed_at"] for item in selected)
                if selected else None
            ),
            "records": selected,
        }

    return {
        "asset_count": sum(bool(summary[a]["record_count"]) for a in summary),
        "total_records": len(analyzed),
        "btc": summary["BTC"],
        "eth": summary["ETH"],
        "data_status": (
            "AVAILABLE" if any(
                summary[a]["known_flow_count"] > 0
                for a in summary
            ) else "INSUFFICIENT_DATA"
        ),
    }


__all__ = [
    "SUPPORTED_ASSETS",
    "analyze_etf_record",
    "analyze_etf_market",
]

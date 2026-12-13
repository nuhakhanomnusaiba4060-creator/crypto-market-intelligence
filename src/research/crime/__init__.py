
"""Free crypto crime intelligence using DeFiLlama public hacks data."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

import httpx


HACKS_API_URL = "https://api.llama.fi/hacks"
DATA_SOURCE = "DeFiLlama"
DATA_SOURCE_URL = "https://defillama.com/hacks"
TIMEOUT_SECONDS = 25.0


class CrimeDataError(Exception):
    """Raised when crime intelligence data cannot be retrieved or parsed."""


def _utc_datetime(timestamp: Any) -> datetime | None:
    """Convert a Unix timestamp into a timezone-aware UTC datetime."""

    if isinstance(timestamp, bool) or not isinstance(timestamp, (int, float)):
        return None

    try:
        return datetime.fromtimestamp(timestamp, tz=timezone.utc)
    except (OverflowError, OSError, ValueError):
        return None


def _valid_amount(value: Any) -> float | None:
    """Return a valid non-negative USD amount, preserving unknown values."""

    if value is None:
        return None

    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None

    amount = float(value)

    if amount < 0 or amount != amount or amount == float("inf"):
        return None

    return amount


def _risk_level(score: float) -> str:
    if score >= 75:
        return "critical"
    if score >= 55:
        return "high"
    if score >= 30:
        return "moderate"
    return "low"


def calculate_incident_risk(
    amount_usd: float | None,
    classification: str | None = None,
    target_type: str | None = None,
    bridge_hack: bool = False,
) -> dict[str, Any]:
    """Calculate a transparent incident impact score.

    This is an internal prioritization model, not a security audit
    or a probability that another exploit will occur.
    """

    if amount_usd is not None and amount_usd < 0:
        raise ValueError("amount_usd cannot be negative")

    if amount_usd is None:
        loss_score = 15.0
        loss_status = "unknown"
    elif amount_usd == 0:
        loss_score = 0.0
        loss_status = "no_reported_net_loss"
    elif amount_usd < 100_000:
        loss_score = 10.0
        loss_status = "reported"
    elif amount_usd < 1_000_000:
        loss_score = 20.0
        loss_status = "reported"
    elif amount_usd < 10_000_000:
        loss_score = 30.0
        loss_status = "reported"
    elif amount_usd < 100_000_000:
        loss_score = 40.0
        loss_status = "reported"
    else:
        loss_score = 50.0
        loss_status = "reported"

    category = (classification or "").lower()
    target = (target_type or "").lower()

    category_score = (
        15.0
        if any(word in category for word in ("key", "rug", "access"))
        else 5.0
        if category
        else 0.0
    )

    target_score = (
        10.0
        if any(word in target for word in ("bridge", "exchange", "cex"))
        else 5.0
        if target
        else 0.0
    )

    bridge_score = 10.0 if bridge_hack else 0.0

    score = min(
        100.0,
        loss_score + category_score + target_score + bridge_score,
    )

    return {
        "risk_score": round(score, 2),
        "risk_level": _risk_level(score),
        "loss_status": loss_status,
        "components": {
            "financial_impact": loss_score,
            "incident_classification": category_score,
            "target_type": target_score,
            "bridge_exposure": bridge_score,
        },
        "model": "crime_impact_v1",
        "limitations": [
            "Score measures reported incident impact, not future exploit probability.",
            "Unknown loss amount is not equivalent to zero loss.",
            "Classification and target weights are internal model assumptions.",
        ],
    }


def normalize_incident(record: dict[str, Any]) -> dict[str, Any]:
    """Normalize one DeFiLlama hack record."""

    if not isinstance(record, dict):
        raise CrimeDataError("Incident record must be a dictionary")

    name = record.get("name")

    if not isinstance(name, str) or not name.strip():
        raise CrimeDataError("Incident is missing a valid name")

    incident_date = _utc_datetime(record.get("date"))

    if incident_date is None:
        raise CrimeDataError(
            f"Incident {name!r} has an invalid or missing date"
        )

    amount = _valid_amount(record.get("amount"))

    raw_chains = record.get("chain")
    if isinstance(raw_chains, list):
        chains = [
            item.strip()
            for item in raw_chains
            if isinstance(item, str) and item.strip()
        ]
    else:
        chains = []

    source = record.get("source")
    if not isinstance(source, str) or not source.strip():
        source = None

    classification = record.get("classification")
    technique = record.get("technique")
    target_type = record.get("targetType")

    if not isinstance(classification, str):
        classification = None

    if not isinstance(technique, str):
        technique = None

    if not isinstance(target_type, str):
        target_type = None

    bridge_hack = record.get("bridgeHack") is True

    risk = calculate_incident_risk(
        amount_usd=amount,
        classification=classification,
        target_type=target_type,
        bridge_hack=bridge_hack,
    )

    return {
        "incident_id": str(
            record.get("defillamaId")
            or f"{name.strip().lower()}:{int(record['date'])}"
        ),
        "name": name.strip(),
        "incident_date": incident_date.isoformat(),
        "amount_lost_usd": amount,
        "returned_funds_usd": _valid_amount(
            record.get("returnedFunds")
        ),
        "classification": classification,
        "technique": technique,
        "target_type": target_type,
        "chains": chains,
        "bridge_hack": bridge_hack,
        "language": record.get("language"),
        "description": record.get("description"),
        "source_url": source,
        "data_provider": DATA_SOURCE,
        "provider_url": DATA_SOURCE_URL,
        "risk": risk,
    }


def fetch_hacks(
    *,
    timeout: float = TIMEOUT_SECONDS,
    client: httpx.Client | None = None,
) -> list[dict[str, Any]]:
    """Fetch and normalize the public DeFiLlama hacks dataset."""

    owns_client = client is None
    session = client or httpx.Client(timeout=timeout)

    try:
        try:
            response = session.get(HACKS_API_URL)
            response.raise_for_status()
            data = response.json()
        except (httpx.HTTPError, ValueError) as exc:
            raise CrimeDataError(
                f"Unable to retrieve DeFiLlama hacks data: {exc}"
            ) from exc

        if not isinstance(data, list):
            raise CrimeDataError(
                "DeFiLlama hacks endpoint returned an unexpected structure"
            )

        incidents = []
        invalid_records = 0

        for record in data:
            try:
                incidents.append(normalize_incident(record))
            except (CrimeDataError, ValueError, TypeError):
                invalid_records += 1

        if not incidents:
            raise CrimeDataError(
                "No valid crime incidents were found in the API response"
            )

        incidents.sort(
            key=lambda item: item["incident_date"],
            reverse=True,
        )

        return incidents

    finally:
        if owns_client:
            session.close()


def summarize_incidents(
    incidents: list[dict[str, Any]],
) -> dict[str, Any]:
    """Summarize normalized incidents without treating unknown losses as zero."""

    if not isinstance(incidents, list):
        raise ValueError("incidents must be a list")

    known_amounts = [
        item["amount_lost_usd"]
        for item in incidents
        if item.get("amount_lost_usd") is not None
    ]

    unknown_amount_count = len(incidents) - len(known_amounts)

    total_known_loss = round(sum(known_amounts), 2)

    levels = {
        level: sum(
            1
            for item in incidents
            if item.get("risk", {}).get("risk_level") == level
        )
        for level in ("low", "moderate", "high", "critical")
    }

    return {
        "provider": DATA_SOURCE,
        "source_url": DATA_SOURCE_URL,
        "retrieved_at": datetime.now(timezone.utc).isoformat(),
        "incident_count": len(incidents),
        "known_loss_incidents": len(known_amounts),
        "unknown_loss_incidents": unknown_amount_count,
        "total_known_loss_usd": total_known_loss,
        "risk_level_counts": levels,
        "limitations": [
            "Totals include only incidents with a published loss amount.",
            "Multi-chain incident losses must not be summed by chain.",
            "Provider records may be revised after new investigations.",
        ],
    }

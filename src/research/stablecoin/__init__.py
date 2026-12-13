
"""Stablecoin intelligence and risk analysis."""

from dataclasses import dataclass
from math import isfinite
from typing import Any, Mapping, Sequence


@dataclass(frozen=True)
class StablecoinResult:
    symbol: str
    price: float | None
    peg_target: float | None
    peg_deviation_pct: float | None
    peg_status: str
    circulating_supply: float | None
    previous_supply: float | None
    supply_change_pct: float | None
    supply_status: str
    risk_level: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "symbol": self.symbol,
            "price": self.price,
            "peg_target": self.peg_target,
            "peg_deviation_pct": self.peg_deviation_pct,
            "peg_status": self.peg_status,
            "circulating_supply": self.circulating_supply,
            "previous_supply": self.previous_supply,
            "supply_change_pct": self.supply_change_pct,
            "supply_status": self.supply_status,
            "risk_level": self.risk_level,
        }


def _number(value: Any) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        result = float(value)
        return result if isfinite(result) and result >= 0 else None
    except (TypeError, ValueError, OverflowError):
        return None


def analyze_stablecoin(
    record: Mapping[str, Any],
    *,
    peg_tolerance_pct: float = 0.5,
    high_risk_deviation_pct: float = 2.0,
) -> StablecoinResult:
    """Analyze one stablecoin using explicitly supplied market data."""

    if not isinstance(record, Mapping):
        raise TypeError("Stablecoin record must be a mapping.")

    if peg_tolerance_pct < 0 or high_risk_deviation_pct <= peg_tolerance_pct:
        raise ValueError("Invalid peg risk thresholds.")

    symbol = str(record.get("symbol") or record.get("name") or "").strip().upper()
    if not symbol:
        symbol = "UNKNOWN"

    price = _number(record.get("price"))
    target = _number(record.get("peg_target"))
    supply = _number(record.get("circulating_supply"))
    previous = _number(record.get("previous_supply"))

    deviation = None
    peg_status = "UNKNOWN"

    if price is not None and target is not None and target > 0:
        deviation = ((price - target) / target) * 100
        absolute_deviation = abs(deviation)

        if absolute_deviation >= high_risk_deviation_pct:
            peg_status = "DEPEG_HIGH"
        elif absolute_deviation > peg_tolerance_pct:
            peg_status = "DEPEG_WARNING"
        else:
            peg_status = "PEG_STABLE"

    supply_change = None
    supply_status = "UNKNOWN"

    if supply is not None and previous is not None and previous > 0:
        supply_change = ((supply - previous) / previous) * 100

        if supply_change > 0:
            supply_status = "GROWING"
        elif supply_change < 0:
            supply_status = "DECLINING"
        else:
            supply_status = "UNCHANGED"

    if peg_status == "DEPEG_HIGH":
        risk = "HIGH"
    elif peg_status == "DEPEG_WARNING":
        risk = "ELEVATED"
    elif peg_status == "PEG_STABLE":
        risk = "LOW"
    else:
        risk = "UNKNOWN"

    return StablecoinResult(
        symbol=symbol,
        price=price,
        peg_target=target,
        peg_deviation_pct=deviation,
        peg_status=peg_status,
        circulating_supply=supply,
        previous_supply=previous,
        supply_change_pct=supply_change,
        supply_status=supply_status,
        risk_level=risk,
    )


def analyze_stablecoin_market(
    records: Sequence[Mapping[str, Any]],
) -> dict[str, Any]:
    """Summarize supplied stablecoin records without inventing missing data."""

    results = [analyze_stablecoin(item) for item in records]

    total_supply = sum(
        item.circulating_supply
        for item in results
        if item.circulating_supply is not None
    )

    return {
        "asset_count": len(results),
        "known_supply_count": sum(
            item.circulating_supply is not None for item in results
        ),
        "total_circulating_supply": total_supply,
        "high_risk_count": sum(
            item.risk_level == "HIGH" for item in results
        ),
        "elevated_risk_count": sum(
            item.risk_level == "ELEVATED" for item in results
        ),
        "unknown_risk_count": sum(
            item.risk_level == "UNKNOWN" for item in results
        ),
        "assets": [item.to_dict() for item in results],
    }


__all__ = [
    "StablecoinResult",
    "analyze_stablecoin",
    "analyze_stablecoin_market",
]

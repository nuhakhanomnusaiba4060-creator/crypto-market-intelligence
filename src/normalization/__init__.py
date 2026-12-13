
"""Data normalization utilities for Crypto Market Intelligence."""

from datetime import date, datetime, timezone
from decimal import Decimal, InvalidOperation
from typing import Any, Mapping


def normalize_symbol(value: Any) -> str:
    """Normalize an asset or trading symbol."""
    if value is None:
        raise ValueError("Symbol cannot be empty.")

    symbol = str(value).strip().upper()

    if not symbol:
        raise ValueError("Symbol cannot be empty.")

    return symbol


def normalize_numeric(value: Any) -> float | None:
    """Convert valid numeric values to finite floats."""
    if value is None or isinstance(value, bool):
        return None

    try:
        number = float(Decimal(str(value).strip()))
    except (InvalidOperation, ValueError, TypeError):
        return None

    if number != number or number in (float("inf"), float("-inf")):
        return None

    return number


def normalize_timestamp(value: Any) -> datetime | None:
    """Normalize timestamps to timezone-aware UTC datetimes."""
    if value is None:
        return None

    try:
        if isinstance(value, datetime):
            result = value
        elif isinstance(value, date):
            result = datetime.combine(value, datetime.min.time())
        elif isinstance(value, (int, float)) and not isinstance(value, bool):
            timestamp = float(value)

            if abs(timestamp) >= 100_000_000_000:
                timestamp /= 1000

            result = datetime.fromtimestamp(timestamp, tz=timezone.utc)
        elif isinstance(value, str):
            text = value.strip()

            if not text:
                return None

            if text.endswith("Z"):
                text = text[:-1] + "+00:00"

            result = datetime.fromisoformat(text)
        else:
            return None

        if result.tzinfo is None:
            result = result.replace(tzinfo=timezone.utc)

        return result.astimezone(timezone.utc)

    except (ValueError, TypeError, OverflowError, OSError):
        return None


def normalize_record(
    record: Mapping[str, Any],
    *,
    numeric_fields: tuple[str, ...] = (),
    timestamp_fields: tuple[str, ...] = (),
    symbol_fields: tuple[str, ...] = ("symbol",),
) -> dict[str, Any]:
    """Normalize explicitly identified fields without changing unknown data."""
    if not isinstance(record, Mapping):
        raise TypeError("Record must be a mapping.")

    result = dict(record)

    for field in numeric_fields:
        if field in result:
            result[field] = normalize_numeric(result[field])

    for field in timestamp_fields:
        if field in result:
            timestamp = normalize_timestamp(result[field])
            result[field] = (
                timestamp.isoformat().replace("+00:00", "Z")
                if timestamp is not None
                else None
            )

    for field in symbol_fields:
        if field in result and result[field] is not None:
            result[field] = normalize_symbol(result[field])

    return result


__all__ = [
    "normalize_symbol",
    "normalize_numeric",
    "normalize_timestamp",
    "normalize_record",
]

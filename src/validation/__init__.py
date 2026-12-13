
"""Data validation framework for Crypto Market Intelligence."""

import math
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class ValidationResult:
    valid: bool
    errors: tuple[str, ...] = ()
    warnings: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return {
            "valid": self.valid,
            "errors": list(self.errors),
            "warnings": list(self.warnings),
        }


@dataclass
class DataValidator:
    """Validate normalized market and financial data."""

    required_fields: tuple[str, ...] = ()
    numeric_ranges: Mapping[str, tuple[float | None, float | None]] = field(
        default_factory=dict
    )

    def validate(self, record: Mapping[str, Any]) -> ValidationResult:
        if not isinstance(record, Mapping):
            return ValidationResult(
                valid=False,
                errors=("Record must be a mapping.",),
            )

        errors: list[str] = []
        warnings: list[str] = []

        for name in self.required_fields:
            if name not in record or record[name] is None:
                errors.append(f"Missing required field: {name}")
            elif isinstance(record[name], str) and not record[name].strip():
                errors.append(f"Empty required field: {name}")

        for name, limits in self.numeric_ranges.items():
            if name not in record or record[name] is None:
                continue

            value = record[name]

            if isinstance(value, bool):
                errors.append(f"{name} must be numeric.")
                continue

            try:
                number = float(value)
            except (TypeError, ValueError, OverflowError):
                errors.append(f"{name} must be numeric.")
                continue

            if not math.isfinite(number):
                errors.append(f"{name} must be finite.")
                continue

            minimum, maximum = limits

            if minimum is not None and number < minimum:
                errors.append(f"{name} is below minimum {minimum}.")

            if maximum is not None and number > maximum:
                errors.append(f"{name} is above maximum {maximum}.")

        return ValidationResult(
            valid=not errors,
            errors=tuple(errors),
            warnings=tuple(warnings),
        )


def validate_market_record(
    record: Mapping[str, Any],
) -> ValidationResult:
    """Validate a basic market data record."""

    validator = DataValidator(
        required_fields=("symbol", "price"),
        numeric_ranges={"price": (0, None)},
    )

    return validator.validate(record)


__all__ = [
    "ValidationResult",
    "DataValidator",
    "validate_market_record",
]

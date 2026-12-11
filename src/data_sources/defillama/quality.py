from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any

from src.data_sources.defillama.collector import (
    CollectionReport,
    CollectedDataset,
)


REQUIRED_DATASETS = {
    "protocol_tvl",
    "chain_tvl",
    "historical_chain_tvl",
    "stablecoins",
    "stablecoin_historical",
    "dex_volume",
}

# These values represent financial or quantity metrics.
# Negative values are not accepted for these fields.
NON_NEGATIVE_METRIC_KEYS = {
    "tvl",
    "totalLiquidityUSD",
    "totalLiquidity",
    "volume",
    "volume24h",
    "totalVolume24h",
    "fees",
    "totalFees",
    "revenue",
    "totalRevenue",
    "supply",
    "circulating",
    "circulatingSupply",
    "marketCap",
    "price",
    "amount",
    "liquidity",
}

IDENTITY_KEYS = (
    "slug",
    "name",
    "symbol",
    "chain",
    "id",
)


@dataclass(frozen=True)
class QualityIssue:
    severity: str
    code: str
    dataset: str
    message: str


@dataclass
class DatasetQuality:
    name: str
    record_count: int
    collection_age_seconds: float | None
    source_timestamp_status: str
    issues: list[QualityIssue] = field(default_factory=list)

    @property
    def valid(self) -> bool:
        return not any(
            issue.severity == "ERROR"
            for issue in self.issues
        )


@dataclass
class QualityReport:
    checked_at: datetime
    datasets: dict[str, DatasetQuality] = field(
        default_factory=dict
    )
    issues: list[QualityIssue] = field(default_factory=list)
    missing_datasets: list[str] = field(default_factory=list)

    @property
    def error_count(self) -> int:
        return sum(
            issue.severity == "ERROR"
            for issue in self.issues
        )

    @property
    def warning_count(self) -> int:
        return sum(
            issue.severity == "WARNING"
            for issue in self.issues
        )

    @property
    def status(self) -> str:
        if self.error_count:
            return "FAILED"
        if self.warning_count:
            return "WARNING"
        return "PASSED"


class DeFiLlamaQualityValidator:
    """Validate collected DeFiLlama datasets."""

    def __init__(
        self,
        max_collection_age: timedelta = timedelta(hours=2),
    ) -> None:
        if max_collection_age.total_seconds() <= 0:
            raise ValueError(
                "max_collection_age must be positive"
            )

        self.max_collection_age = max_collection_age

    @staticmethod
    def _issue(
        severity: str,
        code: str,
        dataset: str,
        message: str,
    ) -> QualityIssue:
        return QualityIssue(
            severity=severity,
            code=code,
            dataset=dataset,
            message=message,
        )

    @staticmethod
    def _records(data: Any) -> list[Any]:
        if isinstance(data, list):
            return data

        if isinstance(data, dict):
            for key in (
                "protocols",
                "peggedAssets",
                "totalDataChart",
            ):
                value = data.get(key)
                if isinstance(value, list):
                    return value

            return [data]

        return []

    @staticmethod
    def _find_source_timestamps(
        value: Any,
        key: str = "",
    ) -> list[datetime]:
        timestamps = []

        if isinstance(value, dict):
            for child_key, child_value in value.items():
                timestamps.extend(
                    DeFiLlamaQualityValidator
                    ._find_source_timestamps(
                        child_value,
                        str(child_key),
                    )
                )

        elif isinstance(value, list):
            for item in value:
                timestamps.extend(
                    DeFiLlamaQualityValidator
                    ._find_source_timestamps(item, key)
                )

        elif (
            isinstance(value, (int, float))
            and not isinstance(value, bool)
            and key.lower() in {
                "timestamp",
                "date",
                "time",
                "updatedat",
                "lastupdated",
            }
        ):
            try:
                # Unix timestamps are expected in seconds.
                parsed = datetime.fromtimestamp(
                    value,
                    tz=timezone.utc,
                )
                timestamps.append(parsed)
            except (ValueError, OverflowError, OSError):
                pass

        return timestamps

    @staticmethod
    def _check_numeric_values(
        value: Any,
        dataset: str,
        issues: list[QualityIssue],
        path: str = "root",
        key: str = "",
    ) -> None:
        if isinstance(value, dict):
            for child_key, child_value in value.items():
                DeFiLlamaQualityValidator._check_numeric_values(
                    child_value,
                    dataset,
                    issues,
                    f"{path}.{child_key}",
                    str(child_key),
                )

        elif isinstance(value, list):
            for index, child_value in enumerate(value):
                DeFiLlamaQualityValidator._check_numeric_values(
                    child_value,
                    dataset,
                    issues,
                    f"{path}[{index}]",
                    key,
                )

        elif (
            isinstance(value, (int, float))
            and not isinstance(value, bool)
        ):
            if not math.isfinite(value):
                issues.append(
                    DeFiLlamaQualityValidator._issue(
                        "ERROR",
                        "NON_FINITE_VALUE",
                        dataset,
                        f"Non-finite number at {path}",
                    )
                )
            elif (
                key in NON_NEGATIVE_METRIC_KEYS
                and value < 0
            ):
                issues.append(
                    DeFiLlamaQualityValidator._issue(
                        "ERROR",
                        "NEGATIVE_METRIC",
                        dataset,
                        f"Negative metric at {path}",
                    )
                )

    @staticmethod
    def _check_duplicates(
        records: list[Any],
        dataset: str,
        issues: list[QualityIssue],
    ) -> None:
        for identity_key in IDENTITY_KEYS:
            seen = set()

            for record in records:
                if not isinstance(record, dict):
                    continue

                identity = record.get(identity_key)

                if identity is None or identity == "":
                    continue

                if not isinstance(
                    identity,
                    (str, int, float),
                ):
                    continue

                normalized = str(identity).strip().lower()

                if not normalized:
                    continue

                if normalized in seen:
                    issues.append(
                        DeFiLlamaQualityValidator._issue(
                            "WARNING",
                            "POSSIBLE_DUPLICATE",
                            dataset,
                            (
                                f"Duplicate {identity_key}: "
                                f"{identity}"
                            ),
                        )
                    )
                    break

                seen.add(normalized)

    def _validate_dataset(
        self,
        name: str,
        dataset: CollectedDataset,
        now: datetime,
    ) -> DatasetQuality:
        issues: list[QualityIssue] = []

        collected_at = dataset.collected_at

        if (
            collected_at.tzinfo is None
            or collected_at.utcoffset() is None
        ):
            issues.append(
                self._issue(
                    "ERROR",
                    "NAIVE_COLLECTION_TIMESTAMP",
                    name,
                    "Collection timestamp must include timezone",
                )
            )
            age_seconds = None
        else:
            age_seconds = (
                now - collected_at.astimezone(timezone.utc)
            ).total_seconds()

            if age_seconds < -60:
                issues.append(
                    self._issue(
                        "ERROR",
                        "FUTURE_COLLECTION_TIMESTAMP",
                        name,
                        "Collection timestamp is in the future",
                    )
                )
            elif age_seconds > self.max_collection_age.total_seconds():
                issues.append(
                    self._issue(
                        "WARNING",
                        "STALE_COLLECTION",
                        name,
                        (
                            "Collected data is older than "
                            f"{self.max_collection_age}"
                        ),
                    )
                )

        if not dataset.data:
            issues.append(
                self._issue(
                    "ERROR",
                    "EMPTY_DATASET",
                    name,
                    "Dataset contains no data",
                )
            )

        records = self._records(dataset.data)

        if not records:
            issues.append(
                self._issue(
                    "ERROR",
                    "INVALID_RECORD_STRUCTURE",
                    name,
                    "Dataset has no recognizable records",
                )
            )

        if any(
            not isinstance(record, dict)
            for record in records
        ):
            # Historical chart APIs can return arrays such as
            # [timestamp, value]. Those are valid records.
            if not (
                isinstance(dataset.data, list)
                and all(
                    isinstance(record, list)
                    and len(record) >= 2
                    for record in dataset.data
                )
            ):
                issues.append(
                    self._issue(
                        "WARNING",
                        "UNEXPECTED_RECORD_SHAPE",
                        name,
                        "Some records are not objects",
                    )
                )

        self._check_duplicates(
            records,
            name,
            issues,
        )

        self._check_numeric_values(
            dataset.data,
            name,
            issues,
        )

        source_timestamps = self._find_source_timestamps(
            dataset.data
        )

        if source_timestamps:
            source_timestamp_status = "AVAILABLE"

            latest_source_time = max(source_timestamps)

            if latest_source_time > now + timedelta(minutes=5):
                issues.append(
                    self._issue(
                        "WARNING",
                        "FUTURE_SOURCE_TIMESTAMP",
                        name,
                        "Source data timestamp is in the future",
                    )
                )
        else:
            source_timestamp_status = "NOT_AVAILABLE"

            issues.append(
                self._issue(
                    "WARNING",
                    "SOURCE_TIMESTAMP_UNKNOWN",
                    name,
                    (
                        "Source update timestamp not found; "
                        "source freshness cannot be confirmed"
                    ),
                )
            )

        return DatasetQuality(
            name=name,
            record_count=dataset.record_count,
            collection_age_seconds=age_seconds,
            source_timestamp_status=source_timestamp_status,
            issues=issues,
        )

    def validate(
        self,
        report: CollectionReport,
        *,
        now: datetime | None = None,
    ) -> QualityReport:
        checked_at = now or datetime.now(timezone.utc)

        if (
            checked_at.tzinfo is None
            or checked_at.utcoffset() is None
        ):
            raise ValueError(
                "Validation time must include timezone"
            )

        checked_at = checked_at.astimezone(timezone.utc)

        result = QualityReport(checked_at=checked_at)

        result.missing_datasets = sorted(
            REQUIRED_DATASETS - set(report.datasets)
        )

        for missing in result.missing_datasets:
            result.issues.append(
                self._issue(
                    "ERROR",
                    "MISSING_DATASET",
                    missing,
                    "Required dataset was not collected",
                )
            )

        for name, dataset in report.datasets.items():
            quality = self._validate_dataset(
                name,
                dataset,
                checked_at,
            )

            result.datasets[name] = quality
            result.issues.extend(quality.issues)

        return result

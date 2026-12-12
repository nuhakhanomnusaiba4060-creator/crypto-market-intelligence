
"""Persist DeFiLlama collection reports using existing repositories."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

from sqlalchemy.orm import Session

from src.data_sources.defillama.collector import CollectionReport
from src.database.models import DataSource
from src.database.repositories import (
    DataSourceRepository,
    OnChainMetricRepository,
)

SOURCE_KEY = "defillama"
SOURCE_NAME = "DeFiLlama"
SOURCE_TYPE = "api"
SOURCE_BASE_URL = "https://api.llama.fi"

DATASET_METRICS = {
    "protocol_tvl": "defillama.protocol_tvl",
    "chain_tvl": "defillama.chain_tvl",
    "historical_chain_tvl": "defillama.historical_chain_tvl",
    "stablecoins": "defillama.stablecoins",
    "stablecoin_historical": "defillama.stablecoin_historical",
    "dex_volume": "defillama.dex_volume",
    "fees": "defillama.fees",
    "revenue": "defillama.revenue",
}


@dataclass(frozen=True)
class PersistenceResult:
    source_id: int
    saved_datasets: int
    saved_records: int
    failed_datasets: tuple[str, ...]
    status: str


def _get_or_create_source(
    repository: DataSourceRepository,
) -> DataSource:
    source = repository.get_by_key(SOURCE_KEY)

    if source is None:
        return repository.create(
            source_key=SOURCE_KEY,
            name=SOURCE_NAME,
            source_type=SOURCE_TYPE,
            base_url=SOURCE_BASE_URL,
            is_active=True,
            config={
                "provider": "DeFiLlama",
                "plan": "free",
                "paid_api": False,
            },
        )

    repository.update(
        source,
        name=SOURCE_NAME,
        source_type=SOURCE_TYPE,
        base_url=SOURCE_BASE_URL,
        is_active=True,
    )
    return source


def persist_collection_report(
    session: Session,
    report: CollectionReport,
) -> PersistenceResult:
    """Persist successful datasets in one atomic transaction.

    The caller owns the session lifecycle. This function commits
    only after all successful datasets have been processed.
    Any exception triggers rollback.
    """

    if not report.datasets:
        raise ValueError(
            "No successful DeFiLlama datasets to persist."
        )

    source_repo = DataSourceRepository(session)
    metric_repo = OnChainMetricRepository(session)

    try:
        source = _get_or_create_source(source_repo)
        saved_datasets = 0
        saved_records = 0

        for dataset_name, dataset in report.datasets.items():
            metric_name = DATASET_METRICS.get(dataset_name)

            if metric_name is None:
                raise ValueError(
                    f"Unsupported DeFiLlama dataset: {dataset_name}"
                )

            if dataset.record_count < 0:
                raise ValueError(
                    f"Invalid record count: {dataset_name}"
                )

            observed_at = dataset.collected_at
            if (
                observed_at.tzinfo is None
                or observed_at.utcoffset() is None
            ):
                observed_at = observed_at.replace(
                    tzinfo=timezone.utc
                )

            payload: dict[str, Any] = {
                "dataset": dataset.name,
                "endpoint": dataset.endpoint,
                "source": dataset.source,
                "collected_at": dataset.collected_at.isoformat(),
                "record_count": dataset.record_count,
                "data": dataset.data,
            }

            metric_repo.save_metric(
                asset_id=None,
                source_id=source.id,
                network=None,
                metric_name=metric_name,
                metric_value=float(dataset.record_count),
                unit="records",
                observed_at=observed_at,
                payload=payload,
            )

            saved_datasets += 1
            saved_records += dataset.record_count

        source_repo.update(
            source,
            last_success_at=datetime.now(timezone.utc),
            last_error_at=None,
        )

        session.commit()

        failed = tuple(sorted(report.errors.keys()))
        status = "PARTIAL" if failed else "SUCCESS"

        return PersistenceResult(
            source_id=source.id,
            saved_datasets=saved_datasets,
            saved_records=saved_records,
            failed_datasets=failed,
            status=status,
        )

    except Exception:
        session.rollback()
        raise

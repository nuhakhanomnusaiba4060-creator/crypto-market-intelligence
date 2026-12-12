
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

from src.data_sources.defillama.client import (
    DeFiLlamaClient,
    DeFiLlamaAPIError,
)


@dataclass(frozen=True)
class CollectedDataset:
    name: str
    endpoint: str
    source: str
    collected_at: datetime
    data: Any
    record_count: int


@dataclass
class CollectionReport:
    started_at: datetime
    finished_at: datetime | None = None
    datasets: dict[str, CollectedDataset] = field(
        default_factory=dict
    )
    errors: dict[str, str] = field(default_factory=dict)

    @property
    def success_count(self) -> int:
        return len(self.datasets)

    @property
    def failure_count(self) -> int:
        return len(self.errors)

    @property
    def status(self) -> str:
        if self.failure_count == 0:
            return "SUCCESS"
        if self.success_count == 0:
            return "FAILED"
        return "PARTIAL"


class DeFiLlamaCollector:
    """Collect public DeFiLlama data without paid endpoints."""

    def __init__(
        self,
        client: DeFiLlamaClient | None = None,
    ) -> None:
        self.client = client or DeFiLlamaClient()
        self._owns_client = client is None

    def close(self) -> None:
        if self._owns_client:
            self.client.close()

    def __enter__(self) -> "DeFiLlamaCollector":
        return self

    def __exit__(self, *args: Any) -> None:
        self.close()

    @staticmethod
    def _count_records(data: Any) -> int:
        if isinstance(data, list):
            return len(data)

        if isinstance(data, dict):
            for key in (
                "protocols",
                "peggedAssets",
                "totalDataChart",
            ):
                value = data.get(key)
                if isinstance(value, list):
                    return len(value)
            return len(data)

        return 1

    def _collect(
        self,
        report: CollectionReport,
        *,
        name: str,
        endpoint: str,
        stablecoin: bool = False,
        params: dict[str, Any] | None = None,
        expected_type: type = dict,
    ) -> None:
        source = (
            "https://stablecoins.llama.fi"
            if stablecoin
            else "https://api.llama.fi"
        )

        try:
            data = self.client.get_json(
                endpoint,
                stablecoin=stablecoin,
                params=params,
                expected_type=expected_type,
            )

            report.datasets[name] = CollectedDataset(
                name=name,
                endpoint=endpoint,
                source=source,
                collected_at=datetime.now(timezone.utc),
                data=data,
                record_count=self._count_records(data),
            )

        except (DeFiLlamaAPIError, ValueError) as exc:
            report.errors[name] = str(exc)

    def collect_all(self) -> CollectionReport:
        report = CollectionReport(
            started_at=datetime.now(timezone.utc)
        )

        self._collect(
            report,
            name="protocol_tvl",
            endpoint="/protocols",
            expected_type=list,
        )

        self._collect(
            report,
            name="chain_tvl",
            endpoint="/v2/chains",
            expected_type=list,
        )

        self._collect(
            report,
            name="historical_chain_tvl",
            endpoint="/v2/historicalChainTvl",
            expected_type=list,
        )

        self._collect(
            report,
            name="stablecoins",
            endpoint="/stablecoins",
            stablecoin=True,
            expected_type=dict,
        )

        self._collect(
            report,
            name="stablecoin_historical",
            endpoint="/stablecoincharts/all",
            stablecoin=True,
            expected_type=list,
        )

        self._collect(
            report,
            name="dex_volume",
            endpoint="/overview/dexs",
            params={
                "excludeTotalDataChart": "true",
                "excludeTotalDataChartBreakdown": "true",
            },
            expected_type=dict,
        )

        # Fees data
        self._collect(
            report,
            name="fees",
            endpoint="/overview/fees",
            expected_type=dict,
        )

        # Revenue data
        self._collect(
            report,
            name="revenue",
            endpoint="/overview/revenue",
            expected_type=dict,
        )

        report.finished_at = datetime.now(timezone.utc)
        return report

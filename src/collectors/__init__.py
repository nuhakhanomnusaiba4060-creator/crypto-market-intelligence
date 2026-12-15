
"""Central collector registry and data collection pipeline."""

from dataclasses import dataclass
from threading import RLock
from typing import Any

from src.database.session import session_scope


class CollectorRegistry:
    """Register and execute data collectors."""

    def __init__(self) -> None:
        self._collectors: dict[str, Any] = {}
        self._lock = RLock()

    def register(
        self,
        name: str,
        collector: Any,
        *,
        replace: bool = False,
    ) -> None:
        key = name.strip().lower()

        if not key:
            raise ValueError("Collector name cannot be empty.")

        if not callable(getattr(collector, "collect", None)) and not callable(
            getattr(collector, "collect_all", None)
        ):
            raise TypeError(
                "Collector must provide collect() or collect_all()."
            )

        with self._lock:
            if key in self._collectors and not replace:
                raise ValueError(f"Collector already registered: {key}")

            self._collectors[key] = collector

    def get(self, name: str) -> Any:
        with self._lock:
            try:
                return self._collectors[name.strip().lower()]
            except KeyError as exc:
                raise KeyError(
                    f"Unknown collector: {name.strip().lower()}"
                ) from exc

    def collect(self, name: str, *args: Any, **kwargs: Any) -> Any:
        collector = self.get(name)
        method = getattr(collector, "collect", None)

        if callable(method):
            return method(*args, **kwargs)

        return collector.collect_all(*args, **kwargs)

    def collect_all(self) -> dict[str, Any]:
        results = {}

        with self._lock:
            collectors = dict(self._collectors)

        for name, collector in collectors.items():
            try:
                method = getattr(collector, "collect", None)
                results[name] = (
                    method()
                    if callable(method)
                    else collector.collect_all()
                )
            except Exception as exc:
                results[name] = {
                    "status": "FAILED",
                    "error": f"{type(exc).__name__}: {exc}",
                }

        return results

    def unregister(self, name: str) -> bool:
        with self._lock:
            return self._collectors.pop(
                name.strip().lower(), None
            ) is not None

    def list_collectors(self) -> tuple[str, ...]:
        with self._lock:
            return tuple(sorted(self._collectors))


@dataclass(frozen=True)
class PipelineResult:
    source: str
    collection_status: str
    persistence_status: str
    collected_records: int
    saved_records: int
    errors: tuple[str, ...] = ()


collector_registry = CollectorRegistry()


def register_existing_collectors(
    *,
    defillama: Any = None,
    rss: Any = None,
    binance: Any = None,
    replace: bool = False,
) -> tuple[str, ...]:
    registered = []

    for name, collector in (
        ("defillama", defillama),
        ("rss", rss),
        ("binance_spot", binance),
    ):
        if collector is not None:
            collector_registry.register(
                name,
                collector,
                replace=replace,
            )
            registered.append(name)

    return tuple(registered)


def initialize_default_collectors(
    *,
    include_defillama: bool = True,
    include_rss: bool = True,
    include_binance: bool = False,
    replace: bool = False,
) -> tuple[str, ...]:
    from src.data_sources.defillama.collector import DeFiLlamaCollector
    from src.data_sources.rss_news_collector import RSSNewsCollector

    defillama = DeFiLlamaCollector() if include_defillama else None
    rss = RSSNewsCollector() if include_rss else None

    binance = None
    if include_binance:
        from src.data_sources.binance_spot import BinanceSpotCollector

        binance = BinanceSpotCollector()

    return register_existing_collectors(
        defillama=defillama,
        rss=rss,
        binance=binance,
        replace=replace,
    )


def run_collection_pipeline(
    *,
    session_factory: Any = None,
    include_defillama: bool = True,
    include_rss: bool = True,
    include_binance: bool = False,
    include_farside: bool = False,
    include_fred: bool = False,
    binance_limit: int = 100,
    binance_timeframe: str = "1h",
) -> dict[str, PipelineResult]:
    """Collect, validate and persist available free data sources."""

    from dataclasses import replace

    from src.data_sources.defillama.collector import DeFiLlamaCollector
    from src.data_sources.defillama.database import (
        persist_collection_report as persist_defillama,
    )
    from src.data_sources.defillama.quality import (
        DeFiLlamaQualityValidator,
    )
    from src.data_sources.rss_news_collector import RSSNewsCollector
    from src.data_sources.rss_news_database import (
        persist_collection_report as persist_rss,
    )

    registry = CollectorRegistry()
    instances = {}

    if include_defillama:
        instances["defillama"] = DeFiLlamaCollector()

    if include_rss:
        instances["rss"] = RSSNewsCollector()

    if include_binance:
        from src.data_sources.binance_spot import BinanceSpotCollector

        instances["binance_spot"] = BinanceSpotCollector()

    for name, collector in instances.items():
        registry.register(name, collector)

    source_names = list(registry.list_collectors())

    if include_farside:
        source_names.append("farside_etf")

    if include_fred:
        source_names.append("fred_macro")

    results: dict[str, PipelineResult] = {}

    try:
        for name in source_names:
            try:
                if name == "farside_etf":
                    from src.data_sources.farside import FarsideETFCollector

                    with session_scope(session_factory) as session:
                        report = FarsideETFCollector(session).collect()

                    collected = int(report.get("total_records", 0))
                    saved_by_asset = report.get("records_saved", {})
                    saved = sum(
                        int(value) for value in saved_by_asset.values()
                    )
                    status = str(
                        report.get("status", "FAILED")
                    ).upper()

                    persistence_status = (
                        "SUCCESS"
                        if status == "SUCCESS" and saved > 0
                        else "NOT_SAVED"
                        if saved == 0
                        else "PARTIAL"
                    )

                    results[name] = PipelineResult(
                        source=name,
                        collection_status=status,
                        persistence_status=persistence_status,
                        collected_records=collected,
                        saved_records=saved,
                        errors=(),
                    )
                    continue

                if name == "fred_macro":
                    from src.data_sources.fred import FREDCollector

                    with session_scope(session_factory) as session:
                        collector = FREDCollector(session)
                        try:
                            report = collector.collect()
                        finally:
                            collector.close()

                    saved = int(report.get("records_saved", 0))
                    status = str(
                        report.get("status", "FAILED")
                    ).upper()
                    errors = tuple(
                        str(error)
                        for error in report.get("errors", [])
                    )

                    persistence_status = (
                        "SUCCESS"
                        if status == "SUCCESS" and saved > 0
                        else "PARTIAL"
                        if saved > 0
                        else "NOT_SAVED"
                    )

                    results[name] = PipelineResult(
                        source=name,
                        collection_status=status,
                        persistence_status=persistence_status,
                        collected_records=saved,
                        saved_records=saved,
                        errors=errors,
                    )
                    continue

                collector = registry.get(name)

                if name == "binance_spot":
                    with session_scope(session_factory) as session:
                        report = collector.collect(
                            session,
                            limit=binance_limit,
                            timeframe=binance_timeframe,
                        )

                    errors = tuple(
                        str(error) for error in report.get("errors", [])
                    )
                    collected = int(report.get("collected", 0))
                    failed = int(report.get("failed", 0))
                    status = str(
                        report.get("status", "FAILED")
                    ).upper()

                    if status == "SUCCESS" and failed == 0:
                        persistence_status = (
                            "SUCCESS" if collected > 0 else "NOT_SAVED"
                        )
                    elif collected > 0:
                        persistence_status = "PARTIAL"
                    else:
                        persistence_status = "NOT_SAVED"

                    results[name] = PipelineResult(
                        source=name,
                        collection_status=status,
                        persistence_status=persistence_status,
                        collected_records=collected,
                        saved_records=collected,
                        errors=errors,
                    )

                else:
                    report = collector.collect_all()

                    if name == "defillama":
                        quality = DeFiLlamaQualityValidator().validate(
                            report
                        )

                        original_record_count = sum(
                            len(dataset.data)
                            for dataset in report.datasets.values()
                            if hasattr(dataset, "data")
                            and isinstance(dataset.data, (list, tuple))
                        )

                        valid_datasets = {
                            dataset_name: dataset
                            for dataset_name, dataset in report.datasets.items()
                            if quality.datasets[dataset_name].valid
                        }

                        quality_errors = {
                            dataset_name: "; ".join(
                                issue.message
                                for issue in quality.datasets[
                                    dataset_name
                                ].issues
                                if issue.severity == "ERROR"
                            )
                            for dataset_name in report.datasets
                            if not quality.datasets[dataset_name].valid
                        }

                        report = replace(
                            report,
                            datasets=valid_datasets,
                            errors={
                                **report.errors,
                                **quality_errors,
                            },
                        )

                        if not report.datasets:
                            raise ValueError(
                                "No valid DeFiLlama datasets available."
                            )

                        with session_scope(session_factory) as session:
                            saved = persist_defillama(session, report)

                        results[name] = PipelineResult(
                            source=name,
                            collection_status=(
                                "PARTIAL" if report.errors else "SUCCESS"
                            ),
                            persistence_status=saved.status,
                            collected_records=original_record_count,
                            saved_records=saved.saved_records,
                            errors=tuple(
                                f"{key}: {value}"
                                for key, value in report.errors.items()
                            ),
                        )

                    elif name == "rss":
                        with session_scope(session_factory) as session:
                            saved = persist_rss(session, report)

                        results[name] = PipelineResult(
                            source=name,
                            collection_status=(
                                "PARTIAL"
                                if report.failed_sources
                                else "SUCCESS"
                            ),
                            persistence_status=saved.status,
                            collected_records=report.collected_count,
                            saved_records=saved.saved_articles,
                            errors=tuple(report.failed_sources),
                        )

            except Exception as exc:
                results[name] = PipelineResult(
                    source=name,
                    collection_status="FAILED",
                    persistence_status="NOT_SAVED",
                    collected_records=0,
                    saved_records=0,
                    errors=(f"{type(exc).__name__}: {exc}",),
                )

    finally:
        for collector in instances.values():
            close = getattr(collector, "close", None)
            if callable(close):
                try:
                    close()
                except Exception:
                    pass

    return results


def close_collectors() -> None:
    with collector_registry._lock:
        collectors = list(collector_registry._collectors.values())

    for collector in collectors:
        close = getattr(collector, "close", None)
        if callable(close):
            close()


__all__ = [
    "CollectorRegistry",
    "PipelineResult",
    "collector_registry",
    "register_existing_collectors",
    "initialize_default_collectors",
    "run_collection_pipeline",
    "close_collectors",
]

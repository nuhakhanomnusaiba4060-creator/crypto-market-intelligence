from datetime import datetime, timezone

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from src.database.base import Base
from src.database.models import DataSource, OnChainMetric
from src.data_sources.defillama.collector import (
    CollectionReport,
    CollectedDataset,
)
from src.data_sources.defillama.database import (
    persist_collection_report,
)

@pytest.fixture
def session():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    factory = sessionmaker(
        bind=engine,
        autoflush=False,
        expire_on_commit=False,
    )
    db = factory()
    try:
        yield db
    finally:
        db.close()
        engine.dispose()

def make_report():
    now = datetime(2026, 1, 1, tzinfo=timezone.utc)
    report = CollectionReport(started_at=now)
    report.finished_at = now

    report.datasets["chain_tvl"] = CollectedDataset(
        name="chain_tvl",
        endpoint="/v2/chains",
        source="https://api.llama.fi",
        collected_at=now,
        data=[
            {"name": "Ethereum", "tvl": 1000.0},
            {"name": "Solana", "tvl": 500.0},
        ],
        record_count=2,
    )
    return report

def test_persists_dataset_and_source(session):
    result = persist_collection_report(session, make_report())

    assert result.status == "SUCCESS"
    assert result.saved_datasets == 1
    assert result.saved_records == 2

    source = session.scalars(
        select(DataSource).where(
            DataSource.source_key == "defillama"
        )
    ).one()

    metric = session.scalars(
        select(OnChainMetric).where(
            OnChainMetric.metric_name
            == "defillama.chain_tvl"
        )
    ).one()

    assert metric.source_id == source.id
    assert metric.metric_value == 2.0
    assert metric.unit == "records"
    assert metric.payload["data"][0]["name"] == "Ethereum"

def test_repeated_timestamp_updates_existing_metric(session):
    report = make_report()

    first = persist_collection_report(session, report)
    second = persist_collection_report(session, report)

    metrics = session.scalars(
        select(OnChainMetric).where(
            OnChainMetric.metric_name
            == "defillama.chain_tvl"
        )
    ).all()

    assert first.saved_datasets == 1
    assert second.saved_datasets == 1
    assert len(metrics) == 1

def test_partial_collection_is_reported(session):
    report = make_report()
    report.errors["dex_volume"] = "Temporary API failure"

    result = persist_collection_report(session, report)

    assert result.status == "PARTIAL"
    assert result.failed_datasets == ("dex_volume",)
    assert result.saved_datasets == 1

def test_empty_report_is_rejected(session):
    report = CollectionReport(
        started_at=datetime.now(timezone.utc)
    )

    with pytest.raises(ValueError):
        persist_collection_report(session, report)

    assert session.query(OnChainMetric).count() == 0

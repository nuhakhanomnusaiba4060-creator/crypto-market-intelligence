
import os
from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from src.database.base import Base
from src.database.models import DataSource
from src.database.repositories.etf import EtfFlowRepository
from src.data_sources.farside import FarsideETFCollector


@pytest.fixture
def session():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(bind=engine)
    TestingSession = sessionmaker(bind=engine)

    db = TestingSession()
    try:
        yield db
    finally:
        db.close()
        engine.dispose()


@pytest.fixture
def repository(session):
    return EtfFlowRepository(session)


@pytest.fixture
def source(session):
    item = DataSource(
        source_key="test-etf-source",
        name="Test ETF Source",
        source_type="api",
        base_url="https://example.com",
    )
    session.add(item)
    session.flush()
    return item


# --------------------------------------------------
# ETF Repository Tests
# --------------------------------------------------

def test_save_flow(repository, source):
    record = repository.save_flow(
        ticker="ibit",
        asset_symbol="BTC",
        net_flow=100,
        inflow=150,
        outflow=50,
        aum=1000,
        observed_at=datetime.now(timezone.utc),
        source_id=source.id,
    )

    assert record.ticker == "IBIT"
    assert record.net_flow == 100


def test_update_existing_flow(repository):
    observed_at = datetime.now(timezone.utc)

    first = repository.save_flow(
        ticker="IBIT",
        net_flow=100,
        observed_at=observed_at,
    )

    second = repository.save_flow(
        ticker="IBIT",
        net_flow=200,
        observed_at=observed_at,
    )

    assert first.id == second.id
    assert second.net_flow == 200


def test_btc_and_eth_records(repository):
    observed_at = datetime.now(timezone.utc)

    btc = repository.save_flow(
        ticker="IBIT",
        asset_symbol="BTC",
        net_flow=100,
        observed_at=observed_at,
    )

    eth = repository.save_flow(
        ticker="ETHA",
        asset_symbol="ETH",
        net_flow=200,
        observed_at=observed_at,
    )

    assert btc.ticker == "IBIT"
    assert eth.ticker == "ETHA"


def test_get_history_with_date_filters(repository, session):
    now = datetime.now(timezone.utc)

    repository.save_flow(
        ticker="IBIT",
        net_flow=100,
        observed_at=now - timedelta(days=2),
    )
    repository.save_flow(
        ticker="IBIT",
        net_flow=200,
        observed_at=now - timedelta(days=1),
    )
    repository.save_flow(
        ticker="IBIT",
        net_flow=300,
        observed_at=now,
    )
    session.flush()

    records = repository.get_flow_history(
        "IBIT",
        start=now - timedelta(days=1),
        end=now,
    )

    assert len(records) == 2

    latest_time = records[0].observed_at
    if latest_time.tzinfo is None:
        latest_time = latest_time.replace(tzinfo=timezone.utc)

    assert latest_time == now


def test_get_history_limit(repository):
    for index in range(5):
        repository.save_flow(
            ticker="IBIT",
            net_flow=index * 100,
            observed_at=datetime.now(timezone.utc)
            + timedelta(seconds=index),
        )

    records = repository.get_flow_history("IBIT", limit=2)
    assert len(records) == 2


def test_invalid_ticker(repository):
    with pytest.raises((ValueError, TypeError)):
        repository.get_flow_history("")


def test_missing_required_fields(repository):
    with pytest.raises((ValueError, TypeError)):
        repository.save_flow(net_flow=100)


def test_invalid_observed_at(repository):
    with pytest.raises((ValueError, TypeError)):
        repository.save_flow(
            ticker="IBIT",
            observed_at="invalid-date",
        )


def test_invalid_history_limit(repository):
    with pytest.raises((ValueError, TypeError)):
        repository.get_flow_history("IBIT", limit=0)


# --------------------------------------------------
# Farside Collector Parsing Tests
# --------------------------------------------------

def test_farside_parse_positive_flow(session):
    collector = FarsideETFCollector(session)

    html = """
    <table>
        <tr>
            <th>Date</th>
            <th>Fund</th>
            <th>Total</th>
        </tr>
        <tr>
            <td>14 Dec 2026</td>
            <td>100.5</td>
            <td>250.5</td>
        </tr>
    </table>
    """

    records = collector._parse_rows(html, "BTC")

    assert len(records) == 1
    assert records[0]["asset_symbol"] == "BTC"
    assert records[0]["net_flow"] == 250_500_000
    assert records[0]["inflow"] == 250_500_000
    assert records[0]["outflow"] == 0


def test_farside_parse_negative_flow(session):
    collector = FarsideETFCollector(session)

    html = """
    <table>
        <tr>
            <th>Date</th>
            <th>Fund</th>
            <th>Total</th>
        </tr>
        <tr>
            <td>14 Dec 2026</td>
            <td>-10.5</td>
            <td>-25.5</td>
        </tr>
    </table>
    """

    records = collector._parse_rows(html, "ETH")

    assert len(records) == 1
    assert records[0]["net_flow"] == -25_500_000
    assert records[0]["inflow"] == 0
    assert records[0]["outflow"] == 25_500_000


def test_farside_missing_flow_is_not_zero(session):
    collector = FarsideETFCollector(session)

    html = """
    <table>
        <tr>
            <th>Date</th>
            <th>Fund</th>
            <th>Total</th>
        </tr>
        <tr>
            <td>14 Dec 2026</td>
            <td>10.5</td>
            <td>—</td>
        </tr>
    </table>
    """

    with pytest.raises(ValueError):
        collector._parse_rows(html, "BTC")


def test_farside_invalid_date_is_ignored(session):
    collector = FarsideETFCollector(session)

    html = """
    <table>
        <tr>
            <th>Date</th>
            <th>Fund</th>
            <th>Total</th>
        </tr>
        <tr>
            <td>Invalid Date</td>
            <td>10.5</td>
            <td>20.5</td>
        </tr>
    </table>
    """

    with pytest.raises(ValueError):
        collector._parse_rows(html, "BTC")


# --------------------------------------------------
# Farside Collector Database Integration Test
# --------------------------------------------------

def test_farside_collect_persists_btc_and_eth(session):
    collector = FarsideETFCollector(session)

    btc_html = """
    <table>
        <tr>
            <th>Date</th>
            <th>Fund</th>
            <th>Total</th>
        </tr>
        <tr>
            <td>14 Dec 2026</td>
            <td>100</td>
            <td>150</td>
        </tr>
    </table>
    """

    eth_html = """
    <table>
        <tr>
            <th>Date</th>
            <th>Fund</th>
            <th>Total</th>
        </tr>
        <tr>
            <td>14 Dec 2026</td>
            <td>-20</td>
            <td>-30</td>
        </tr>
    </table>
    """

    def fake_fetch(url):
        if url.endswith("/BTC/"):
            return btc_html
        if url.endswith("/ETH/"):
            return eth_html
        raise AssertionError(f"Unexpected URL: {url}")

    collector._fetch_html = fake_fetch

    result = collector.collect()

    assert result["status"] == "success"
    assert result["records_saved"]["BTC"] == 1
    assert result["records_saved"]["ETH"] == 1
    assert result["total_records"] == 2

    btc_records = collector.repository.get_flow_history(
        "BTC-SPOT-TOTAL"
    )
    eth_records = collector.repository.get_flow_history(
        "ETH-SPOT-TOTAL"
    )

    assert len(btc_records) == 1
    assert len(eth_records) == 1

    assert btc_records[0].net_flow == 150_000_000
    assert eth_records[0].net_flow == -30_000_000

    assert btc_records[0].source_id is not None
    assert eth_records[0].source_id is not None

@pytest.mark.skipif(
    os.getenv("RUN_LIVE_ETF_TESTS") != "1",
    reason="Live ETF tests are disabled by default",
)
def test_farside_live_fetch_and_database_persistence(session):
    collector = FarsideETFCollector(session)

    result = collector.collect()

    assert result["status"] == "success"
    assert result["records_saved"]["BTC"] > 0
    assert result["records_saved"]["ETH"] > 0

    for asset, ticker in (
        ("BTC", "BTC-SPOT-TOTAL"),
        ("ETH", "ETH-SPOT-TOTAL"),
    ):
        records = collector.repository.get_flow_history(
            ticker,
            limit=1000,
        )

        assert len(records) == result["records_saved"][asset]
        assert len(records) >= 100
        assert all(record.source_id is not None for record in records)

        observed_dates = [
            record.observed_at.date()
            for record in records
        ]

        assert observed_dates == sorted(observed_dates, reverse=True)
        assert len(observed_dates) == len(set(observed_dates))
        assert (observed_dates[0] - observed_dates[-1]).days >= 90

        for record in records:
            assert record.payload
            assert record.payload["source"] == "Farside Investors"
            assert record.payload["source_url"]
            assert record.payload["unit"] == "USD"
            assert record.payload["raw_total"] is not None
            assert record.net_flow is not None


from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from html.parser import HTMLParser
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from src.database.models import DataSource
from src.database.repositories.etf import EtfFlowRepository


SOURCE_KEY = "farside_etf_flows"


ETF_URLS = {
    "BTC": "https://farside.co.uk/bitcoin-etf-flow-all-data/",
    "ETH": "https://farside.co.uk/ethereum-etf-flow-all-data/",
}

TIMEOUT = 30
USER_AGENT = "CryptoMarketIntelligence/1.0"


class ETFTableParser(HTMLParser):
    """Extract HTML table rows without external parsing dependencies."""

    def __init__(self):
        super().__init__()
        self.rows = []
        self.current_row = None
        self.current_cell = None
        self.in_table = False

    def handle_starttag(self, tag, attrs):
        if tag == "table":
            self.in_table = True
        elif self.in_table and tag == "tr":
            self.current_row = []
        elif self.in_table and tag in ("td", "th"):
            self.current_cell = []

    def handle_data(self, data):
        if self.current_cell is not None:
            self.current_cell.append(data)

    def handle_endtag(self, tag):
        if not self.in_table:
            return

        if tag in ("td", "th") and self.current_cell is not None:
            value = " ".join("".join(self.current_cell).split())
            self.current_row.append(value)
            self.current_cell = None

        elif tag == "tr" and self.current_row is not None:
            if self.current_row:
                self.rows.append(self.current_row)
            self.current_row = None

        elif tag == "table":
            self.in_table = False


class FarsideETFCollector:
    """Collect BTC and ETH spot ETF aggregate daily flows."""

    def __init__(self, session):
        self.session = session
        self.repository = EtfFlowRepository(session)

    def _fetch_html(self, url: str) -> str:
        request = Request(
            url,
            headers={
                "User-Agent": USER_AGENT,
                "Accept": "text/html",
            },
        )

        try:
            with urlopen(request, timeout=TIMEOUT) as response:
                return response.read().decode("utf-8", errors="replace")
        except (HTTPError, URLError, TimeoutError) as exc:
            raise RuntimeError(
                f"Farside request failed: {url}: {exc}"
            ) from exc

    @staticmethod
    def _parse_value(value: str) -> float | None:
        value = value.strip().replace(",", "").replace("$", "")

        if not value or value in {"-", "—", "–", "N/A"}:
            return None

        negative = value.startswith("(") and value.endswith(")")

        if negative:
            value = value[1:-1].strip()

        value = value.replace("−", "-")

        try:
            number = float(value)
        except (ValueError, TypeError):
            return None

        if not number == number:
            return None

        return -abs(number) if negative else number

    @staticmethod
    def _parse_date(value: str) -> datetime | None:
        value = " ".join(value.split())

        try:
            parsed = datetime.strptime(value, "%d %b %Y")
            return parsed.replace(tzinfo=timezone.utc)
        except ValueError:
            return None

    def _parse_rows(self, html: str, asset: str) -> list[dict]:
        parser = ETFTableParser()
        parser.feed(html)

        records = []

        for row in parser.rows:
            if len(row) < 3:
                continue

            observed_at = self._parse_date(row[0])

            if observed_at is None:
                continue

            # Farside's final column is the aggregate daily Total.
            raw_total = row[-1]
            flow_millions = self._parse_value(raw_total)

            # Missing/unreported values must never become zero.
            if flow_millions is None:
                continue

            flow_usd = flow_millions * 1_000_000

            if not -10_000_000_000 <= flow_usd <= 10_000_000_000:
                continue

            records.append({
                "ticker": f"{asset}-SPOT-TOTAL",
                "asset_symbol": asset,
                "net_flow": flow_usd,
                "inflow": max(flow_usd, 0),
                "outflow": max(-flow_usd, 0),
                "observed_at": observed_at,
                "raw_total": raw_total,
            })

        if not records:
            raise ValueError(
                f"No valid {asset} ETF flow records found. "
                "Source layout may have changed or returned incomplete data."
            )

        return records

    def _get_source_id(self) -> int:
        source = (
            self.session.query(DataSource)
            .filter_by(source_key=SOURCE_KEY)
            .first()
        )

        if source is None:
            source = DataSource(
                source_key=SOURCE_KEY,
                name="Farside Investors ETF Flows",
                source_type="website",
                base_url="https://farside.co.uk/",
                is_active=True,
            )
            self.session.add(source)
            self.session.flush()

        return source.id

    def collect(self) -> dict:
        """Fetch both assets first, then persist their historical records."""

        fetched = {}

        for asset, url in ETF_URLS.items():
            html = self._fetch_html(url)
            fetched[asset] = self._parse_rows(html, asset)

        source_id = self._get_source_id()
        collected_at = datetime.now(timezone.utc).isoformat()

        saved = {}

        for asset, records in fetched.items():
            count = 0

            for record in records:
                payload = {
                    "source": "Farside Investors",
                    "source_url": ETF_URLS[asset],
                    "collected_at": collected_at,
                    "unit": "USD",
                    "original_unit": "USD million",
                    "raw_total": record["raw_total"],
                    "method": "Farside published aggregate Total column",
                }

                self.repository.save_flow(
                    ticker=record["ticker"],
                    asset_symbol=record["asset_symbol"],
                    net_flow=record["net_flow"],
                    inflow=record["inflow"],
                    outflow=record["outflow"],
                    observed_at=record["observed_at"],
                    source_id=source_id,
                    payload=payload,
                )
                count += 1

            saved[asset] = count

        self.session.commit()

        return {
            "source": "Farside Investors",
            "status": "success",
            "records_saved": saved,
            "total_records": sum(saved.values()),
            "collected_at": collected_at,
        }

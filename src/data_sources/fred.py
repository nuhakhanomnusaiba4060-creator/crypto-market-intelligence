
"""FRED macroeconomic data collector with database persistence."""

from __future__ import annotations

import math
import os
from datetime import datetime, timezone

import httpx

from src.database.models import DataSource
from src.database.repositories.macro import MacroDataRepository


FRED_API_URL = "https://api.stlouisfed.org/fred/series/observations"

FRED_SERIES = {
    "GDP": {
        "series_id": "GDP",
        "unit": "Billions of USD",
        "region": "United States",
    },
    "CPI": {
        "series_id": "CPIAUCSL",
        "unit": "Index",
        "region": "United States",
    },
    "PCE": {
        "series_id": "PCEPI",
        "unit": "Index",
        "region": "United States",
    },
    "UNEMPLOYMENT": {
        "series_id": "UNRATE",
        "unit": "Percent",
        "region": "United States",
    },
    "FED_FUNDS_RATE": {
        "series_id": "FEDFUNDS",
        "unit": "Percent",
        "region": "United States",
    },
    "TREASURY_2Y": {
        "series_id": "DGS2",
        "unit": "Percent",
        "region": "United States",
    },
    "TREASURY_10Y": {
        "series_id": "DGS10",
        "unit": "Percent",
        "region": "United States",
    },
    "USD_BROAD_INDEX": {
        "series_id": "DTWEXBGS",
        "unit": "Index",
        "region": "United States",
    },
}


class FREDCollector:
    """Collect free FRED observations and persist them in macro_data."""

    def __init__(
        self,
        session,
        api_key: str | None = None,
        transport: httpx.BaseTransport | None = None,
        timeout: float = 30.0,
    ) -> None:
        self.session = session
        self.api_key = api_key or os.getenv("FRED_API_KEY")
        self.repository = MacroDataRepository(session)
        self.client = httpx.Client(
            timeout=timeout,
            transport=transport,
            headers={
                "Accept": "application/json",
                "User-Agent": "CryptoMarketIntelligence/1.0",
            },
        )

    def close(self) -> None:
        self.client.close()

    def _get_source(self) -> DataSource:
        source = (
            self.session.query(DataSource)
            .filter_by(source_key="fred_macro")
            .first()
        )

        if source is None:
            source = DataSource(
                source_key="fred_macro",
                name="Federal Reserve Economic Data",
                source_type="api",
                base_url="https://api.stlouisfed.org/fred/",
                is_active=True,
                config={"provider": "FRED"},
            )
            self.session.add(source)
            self.session.flush()

        return source

    def _fetch_series(self, series_id: str) -> list[dict]:
        response = self.client.get(
            FRED_API_URL,
            params={
                "series_id": series_id,
                "api_key": self.api_key,
                "file_type": "json",
                "sort_order": "desc",
                "limit": 5,
            },
        )
        response.raise_for_status()

        data = response.json()
        observations = data.get("observations")

        if not isinstance(observations, list):
            raise ValueError(
                f"Invalid FRED response for {series_id}."
            )

        return observations

    def collect(self) -> dict:
        """Collect recent observations for all configured indicators."""

        if not self.api_key:
            return {
                "source": "FRED",
                "status": "FAILED",
                "records_saved": 0,
                "errors": ["FRED_API_KEY is missing."],
                "collected_at": datetime.now(timezone.utc).isoformat(),
            }

        collected_at = datetime.now(timezone.utc).isoformat()
        saved = 0
        failed = 0
        errors = []

        try:
            source = self._get_source()

            for indicator, config in FRED_SERIES.items():
                series_id = config["series_id"]

                try:
                    observations = self._fetch_series(series_id)
                    series_saved = 0

                    for observation in observations:
                        raw_value = observation.get("value")
                        raw_date = observation.get("date")

                        if not raw_value or raw_value == ".":
                            continue

                        value = float(raw_value)

                        if not math.isfinite(value):
                            continue

                        observed_at = datetime.strptime(
                            raw_date,
                            "%Y-%m-%d",
                        ).replace(tzinfo=timezone.utc)

                        self.repository.save_observation(
                            source_id=source.id,
                            indicator=indicator,
                            value=value,
                            unit=config["unit"],
                            region=config["region"],
                            observed_at=observed_at,
                            payload={
                                "provider": "FRED",
                                "series_id": series_id,
                                "raw_observation": observation,
                                "collected_at": collected_at,
                            },
                        )

                        series_saved += 1

                    saved += series_saved

                    if series_saved == 0:
                        failed += 1
                        errors.append(
                            f"{indicator}: no valid observations."
                        )

                except (
                    httpx.HTTPError,
                    ValueError,
                    KeyError,
                    TypeError,
                ) as exc:
                    failed += 1
                    errors.append(
                        f"{indicator}: {type(exc).__name__}: {exc}"
                    )

            if saved > 0:
                source.last_success_at = datetime.now(timezone.utc)
                self.session.commit()
            else:
                self.session.rollback()

            status = (
                "SUCCESS"
                if failed == 0 and saved > 0
                else "PARTIAL"
                if saved > 0
                else "FAILED"
            )

            return {
                "source": "FRED",
                "status": status,
                "records_saved": saved,
                "series_processed": len(FRED_SERIES),
                "series_failed": failed,
                "errors": errors,
                "collected_at": collected_at,
            }

        except Exception:
            self.session.rollback()
            raise

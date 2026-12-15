
"""FRED macroeconomic data collector with latest and historical persistence."""

from __future__ import annotations

import math
import os
from datetime import date, datetime, timezone

import httpx

from src.database.models import DataSource
from src.database.repositories.macro import MacroDataRepository


FRED_API_URL = "https://api.stlouisfed.org/fred/series/observations"
FRED_PAGE_LIMIT = 100000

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
    """Collect and persist FRED macroeconomic observations."""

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

    @staticmethod
    def _parse_date(value: str | None) -> date | None:
        if not value:
            return None

        normalized = value.strip().replace("Z", "+00:00")

        try:
            return datetime.fromisoformat(normalized).date()
        except ValueError:
            return date.fromisoformat(normalized)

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

    def _fetch_series(
        self,
        series_id: str,
        *,
        start_date: date | None = None,
        end_date: date | None = None,
    ) -> list[dict]:
        historical = start_date is not None

        params = {
            "series_id": series_id,
            "api_key": self.api_key,
            "file_type": "json",
            "sort_order": "asc" if historical else "desc",
            "limit": FRED_PAGE_LIMIT if historical else 5,
        }

        if start_date is not None:
            params["observation_start"] = start_date.isoformat()

        if end_date is not None:
            params["observation_end"] = end_date.isoformat()

        observations = []
        offset = 0

        while True:
            response = self.client.get(
                FRED_API_URL,
                params={**params, "offset": offset},
            )
            response.raise_for_status()

            data = response.json()
            page = data.get("observations")

            if not isinstance(page, list):
                raise ValueError(
                    f"Invalid FRED response for {series_id}."
                )

            observations.extend(page)

            if not historical or len(page) < FRED_PAGE_LIMIT:
                break

            offset += len(page)

        return observations

    def collect(
        self,
        start_date: str | None = None,
        end_date: str | None = None,
    ) -> dict:
        """Collect latest observations or historical observations.

        Historical mode is activated by explicitly providing start_date,
        or by COLLECTION_MODE=backfill in the environment.
        """

        if not self.api_key:
            return {
                "source": "FRED",
                "status": "FAILED",
                "records_saved": 0,
                "errors": ["FRED_API_KEY is missing."],
                "collected_at": datetime.now(timezone.utc).isoformat(),
            }

        historical = (
            start_date is not None
            or os.getenv("COLLECTION_MODE", "latest").lower() == "backfill"
        )

        if historical:
            start = self._parse_date(
                start_date
                or os.getenv("BACKFILL_START")
                or "1947-01-01"
            )
            end = self._parse_date(
                end_date or os.getenv("BACKFILL_END")
            )

            if start is None:
                raise ValueError("Historical start date is required.")

            if end is not None and start > end:
                raise ValueError(
                    "FRED backfill start date must not exceed end date."
                )
        else:
            start = None
            end = None

        collected_at = datetime.now(timezone.utc).isoformat()
        saved = 0
        failed = 0
        errors = []

        try:
            source = self._get_source()

            for indicator, config in FRED_SERIES.items():
                series_id = config["series_id"]

                try:
                    observations = self._fetch_series(
                        series_id,
                        start_date=start,
                        end_date=end,
                    )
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
                                "collection_mode": (
                                    "backfill" if historical else "latest"
                                ),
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
                "mode": "backfill" if historical else "latest",
                "records_saved": saved,
                "series_processed": len(FRED_SERIES),
                "series_failed": failed,
                "backfill_start": start.isoformat() if start else None,
                "backfill_end": end.isoformat() if end else None,
                "errors": errors,
                "collected_at": collected_at,
            }

        except Exception:
            self.session.rollback()
            raise

"""Binance public Spot market data collector."""

from __future__ import annotations

import logging
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from typing import Any

import httpx
from sqlalchemy.orm import Session

from src.database.repositories import (
    AssetRepository,
    DataSourceRepository,
    MarketDataRepository,
)

logger = logging.getLogger(__name__)

BASE_URL = "https://data-api.binance.vision"

EXCLUDED_BASE_ASSETS = {
    "AAPL", "AMZN", "COIN", "GOOGL", "GOOG", "META",
    "MSFT", "MSTR", "NVDA", "QQQ", "SPY", "TSLA",
    "NFLX", "BABA", "ORCL", "AMD", "INTC", "HOOD",
    "PLTR", "CRCL", "AVGO", "ARM", "SMCI",
}

LEVERAGED_SUFFIXES = ("UP", "DOWN", "BULL", "BEAR")

TIMEFRAME_MAP = {
    "1m": 60_000,
    "5m": 300_000,
    "15m": 900_000,
    "30m": 1_800_000,
    "1h": 3_600_000,
    "2h": 7_200_000,
    "4h": 14_400_000,
    "6h": 21_600_000,
    "8h": 28_800_000,
    "12h": 43_200_000,
    "1d": 86_400_000,
    "3d": 259_200_000,
    "1w": 604_800_000,
}


class BinanceSpotCollector:
    """Collect Binance USDT Spot OHLCV data."""

    SOURCE_KEY = "binance_spot"
    SOURCE_NAME = "Binance Public Spot API"

    def __init__(
        self,
        *,
        base_url: str = BASE_URL,
        timeout: float = 20.0,
        workers: int = 8,
    ) -> None:
        if not 1 <= workers <= 12:
            raise ValueError("workers must be between 1 and 12.")

        self.base_url = base_url.rstrip("/")
        self.workers = workers

        self.client = httpx.Client(
            timeout=httpx.Timeout(timeout),
            headers={
                "User-Agent": "CryptoMarketIntelligence/1.0",
                "Accept": "application/json",
            },
        )

    def close(self) -> None:
        self.client.close()

    def _get(
        self,
        endpoint: str,
        params: dict[str, Any] | None = None,
    ) -> Any:
        retryable_statuses = {
            408, 418, 425, 429, 500, 502, 503, 504
        }

        for attempt in range(4):
            try:
                response = self.client.get(
                    f"{self.base_url}{endpoint}",
                    params=params,
                )

                if response.status_code in retryable_statuses:
                    if attempt == 3:
                        response.raise_for_status()

                    delay = min(2 ** (attempt + 1), 8)

                    logger.warning(
                        "Retryable Binance API response %s "
                        "for %s; retry %s/3 in %ss.",
                        response.status_code,
                        endpoint,
                        attempt + 1,
                        delay,
                    )

                    time.sleep(delay)
                    continue

                response.raise_for_status()
                return response.json()

            except (httpx.TimeoutException, httpx.NetworkError):
                if attempt == 3:
                    raise

                delay = min(2 ** attempt, 8)

                logger.warning(
                    "Binance API network error for %s; "
                    "retry %s/3 in %ss.",
                    endpoint,
                    attempt + 1,
                    delay,
                )

                time.sleep(delay)

        raise RuntimeError(
            f"API request failed after retries: {endpoint}"
        )

    @staticmethod
    def _is_valid_spot_symbol(
        item: dict[str, Any],
    ) -> bool:
        symbol = str(item.get("symbol", "")).upper()
        base = str(item.get("baseAsset", "")).upper()

        if not symbol.endswith("USDT"):
            return False

        if item.get("status") != "TRADING":
            return False

        if item.get("isSpotTradingAllowed") is not True:
            return False

        permissions = item.get("permissions") or []
        permission_sets = item.get("permissionSets") or []

        has_spot_permission = (
            "SPOT" in permissions
            or any(
                "SPOT" in group
                for group in permission_sets
                if isinstance(group, (list, tuple, set))
            )
        )

        if (permissions or permission_sets) and not has_spot_permission:
            return False

        if base in EXCLUDED_BASE_ASSETS:
            return False

        if any(
            base.endswith(suffix)
            for suffix in LEVERAGED_SUFFIXES
        ):
            return False

        if base.endswith(("2L", "2S", "3L", "3S", "5L", "5S")):
            return False

        return True

    @staticmethod
    def _database_asset_symbol(
        item: dict[str, Any],
    ) -> str:
        """Keep BTC and ETH symbols consistent with the dashboard."""

        base = str(item["base_asset"]).upper()

        if base in {"BTC", "ETH"}:
            return base

        return str(item["symbol"]).upper()

    def get_top_spot_symbols(
        self,
        limit: int = 500,
    ) -> list[dict[str, Any]]:
        if not 1 <= limit <= 500:
            raise ValueError("limit must be between 1 and 500.")

        exchange_info = self._get("/api/v3/exchangeInfo")
        tickers = self._get("/api/v3/ticker/24hr")

        eligible = {
            item["symbol"]: item
            for item in exchange_info.get("symbols", [])
            if self._is_valid_spot_symbol(item)
        }

        ranked = []

        for ticker in tickers:
            symbol = ticker.get("symbol")

            if symbol not in eligible:
                continue

            try:
                quote_volume = float(
                    ticker.get("quoteVolume", 0)
                )
            except (TypeError, ValueError):
                continue

            if quote_volume <= 0:
                continue

            ranked.append({
                "symbol": symbol,
                "base_asset": eligible[symbol]["baseAsset"],
                "quote_volume": quote_volume,
            })

        ranked.sort(
            key=lambda item: item["quote_volume"],
            reverse=True,
        )

        return ranked[:limit]

    def _fetch_latest_closed_candle(
        self,
        symbol: str,
        timeframe: str,
    ) -> dict[str, Any] | None:
        rows = self._get(
            "/api/v3/klines",
            params={
                "symbol": symbol,
                "interval": timeframe,
                "limit": 2,
            },
        )

        if not rows:
            return None

        now_ms = int(
            datetime.now(timezone.utc).timestamp() * 1000
        )

        closed = [
            row for row in rows
            if int(row[6]) < now_ms
        ]

        if not closed:
            return None

        row = closed[-1]

        return {
            "open_price": float(row[1]),
            "high_price": float(row[2]),
            "low_price": float(row[3]),
            "close_price": float(row[4]),
            "volume": float(row[5]),
            "quote_volume": float(row[7]),
            "trade_count": int(row[8]),
            "candle_open_time": datetime.fromtimestamp(
                int(row[0]) / 1000,
                tz=timezone.utc,
            ),
            "candle_close_time": datetime.fromtimestamp(
                int(row[6]) / 1000,
                tz=timezone.utc,
            ),
        }

    def backfill(
        self,
        session: Session,
        *,
        start: datetime,
        end: datetime,
        limit: int = 500,
        timeframe: str = "1h",
        max_candles_per_symbol: int = 10000,
        base_assets: set[str] | None = None,
        spot_symbols: set[str] | None = None,
    ) -> dict[str, Any]:
        """Backfill historical closed OHLCV candles."""

        if timeframe not in TIMEFRAME_MAP:
            raise ValueError(
                f"Unsupported timeframe: {timeframe}"
            )

        if not isinstance(start, datetime) or not isinstance(end, datetime):
            raise TypeError(
                "start and end must be datetime objects."
            )

        if start.tzinfo is None:
            start = start.replace(tzinfo=timezone.utc)

        if end.tzinfo is None:
            end = end.replace(tzinfo=timezone.utc)

        start = start.astimezone(timezone.utc)
        end = end.astimezone(timezone.utc)

        if start >= end:
            raise ValueError(
                "start must be earlier than end."
            )

        if max_candles_per_symbol < 1:
            raise ValueError(
                "max_candles_per_symbol must be positive."
            )

        if spot_symbols is not None and base_assets is not None:
            raise ValueError(
                "Use spot_symbols or base_assets, not both."
            )

        assets = AssetRepository(session)
        sources = DataSourceRepository(session)
        market_data = MarketDataRepository(session)

        source = sources.get_by_key(self.SOURCE_KEY)

        if source is None:
            source = sources.create(
                source_key=self.SOURCE_KEY,
                name=self.SOURCE_NAME,
                source_type="exchange_api",
                base_url=self.base_url,
                is_active=True,
                config={
                    "market": "spot",
                    "quote_asset": "USDT",
                    "ranking": "24h_quote_volume",
                },
            )

        symbols = self.get_top_spot_symbols(limit=limit)

        if spot_symbols is not None:
            requested_symbols = {
                item.upper() for item in spot_symbols
            }

            symbols = [
                item for item in symbols
                if item["symbol"].upper() in requested_symbols
            ]

        elif base_assets is not None:
            requested_assets = {
                item.upper() for item in base_assets
            }

            symbols = [
                item for item in symbols
                if item["base_asset"].upper() in requested_assets
            ]

        result = {
            "status": "SUCCESS",
            "source": self.SOURCE_KEY,
            "timeframe": timeframe,
            "eligible_pairs": len(symbols),
            "collected": 0,
            "failed": 0,
            "skipped": 0,
            "errors": [],
            "started_at": datetime.now(timezone.utc).isoformat(),
        }

        start_ms = int(start.timestamp() * 1000)
        end_ms = int(end.timestamp() * 1000)

        now_ms = int(
            datetime.now(timezone.utc).timestamp() * 1000
        )

        interval_ms = TIMEFRAME_MAP[timeframe]
        total_symbols = len(symbols)

        try:
            for symbol_index, item in enumerate(
                symbols,
                start=1,
            ):
                symbol = item["symbol"]

                logger.info(
                    "Binance backfill progress: %s/%s (%s), "
                    "timeframe=%s.",
                    symbol_index,
                    total_symbols,
                    symbol,
                    timeframe,
                )

                try:
                    asset_symbol = self._database_asset_symbol(item)

                    asset = assets.get_by_symbol(asset_symbol)

                    if asset is None:
                        asset = assets.create(
                            symbol=asset_symbol,
                            name=item["base_asset"],
                            asset_type="cryptocurrency",
                            is_active=True,
                        )

                    cursor = start_ms
                    symbol_count = 0

                    while (
                        cursor <= end_ms
                        and symbol_count < max_candles_per_symbol
                    ):
                        remaining = (
                            max_candles_per_symbol - symbol_count
                        )

                        batch_limit = min(1000, remaining)

                        rows = self._get(
                            "/api/v3/klines",
                            params={
                                "symbol": symbol,
                                "interval": timeframe,
                                "startTime": cursor,
                                "endTime": end_ms,
                                "limit": batch_limit,
                            },
                        )

                        if not rows:
                            break

                        last_open_ms = None

                        for row in rows:
                            opened_ms = int(row[0])
                            closed_ms = int(row[6])

                            last_open_ms = opened_ms

                            if closed_ms >= now_ms:
                                continue

                            if (
                                opened_ms < start_ms
                                or opened_ms > end_ms
                            ):
                                continue

                            if closed_ms > end_ms:
                                continue

                            candle_data = {
                                "open_price": float(row[1]),
                                "high_price": float(row[2]),
                                "low_price": float(row[3]),
                                "close_price": float(row[4]),
                                "volume": float(row[5]),
                                "quote_volume": float(row[7]),
                                "trade_count": int(row[8]),
                                "candle_open_time": datetime.fromtimestamp(
                                    opened_ms / 1000,
                                    tz=timezone.utc,
                                ),
                                "candle_close_time": datetime.fromtimestamp(
                                    closed_ms / 1000,
                                    tz=timezone.utc,
                                ),
                            }

                            market_data.save_candle(
                                asset_id=asset.id,
                                source_id=source.id,
                                timeframe=timeframe,
                                **candle_data,
                            )

                            result["collected"] += 1
                            symbol_count += 1

                            if symbol_count >= max_candles_per_symbol:
                                break

                        session.commit()

                        if (
                            last_open_ms is None
                            or len(rows) < batch_limit
                            or symbol_count >= max_candles_per_symbol
                        ):
                            break

                        next_cursor = (
                            last_open_ms + interval_ms
                        )

                        if next_cursor <= cursor:
                            break

                        cursor = next_cursor

                    if symbol_count == 0:
                        result["skipped"] += 1

                    logger.info(
                        "Binance backfill completed for %s: "
                        "%s candles.",
                        symbol,
                        symbol_count,
                    )

                except Exception as exc:
                    session.rollback()

                    result["failed"] += 1

                    result["errors"].append(
                        f"{symbol}: {type(exc).__name__}: "
                        f"{str(exc)[:200]}"
                    )

                    logger.exception(
                        "Binance historical collection failed "
                        "for %s.",
                        symbol,
                    )

            if result["failed"] and not result["collected"]:
                result["status"] = "FAILED"

            elif result["failed"]:
                result["status"] = "PARTIAL"

            source.last_success_at = datetime.now(timezone.utc)

            session.commit()

        except Exception:
            session.rollback()
            raise

        result["finished_at"] = datetime.now(
            timezone.utc
        ).isoformat()

        logger.info(
            "Binance backfill summary: eligible=%s, "
            "collected=%s, failed=%s, skipped=%s, status=%s.",
            result["eligible_pairs"],
            result["collected"],
            result["failed"],
            result["skipped"],
            result["status"],
        )

        return result

    def collect(
        self,
        session: Session,
        *,
        limit: int = 500,
        timeframe: str = "1h",
    ) -> dict[str, Any]:
        """Collect the latest closed candle for each eligible pair."""

        if timeframe not in TIMEFRAME_MAP:
            raise ValueError(
                f"Unsupported timeframe: {timeframe}"
            )

        assets = AssetRepository(session)
        sources = DataSourceRepository(session)
        market_data = MarketDataRepository(session)

        source = sources.get_by_key(self.SOURCE_KEY)

        if source is None:
            source = sources.create(
                source_key=self.SOURCE_KEY,
                name=self.SOURCE_NAME,
                source_type="exchange_api",
                base_url=self.base_url,
                is_active=True,
                config={
                    "market": "spot",
                    "quote_asset": "USDT",
                    "ranking": "24h_quote_volume",
                },
            )

        symbols = self.get_top_spot_symbols(limit=limit)

        result = {
            "status": "SUCCESS",
            "source": self.SOURCE_KEY,
            "timeframe": timeframe,
            "requested_limit": limit,
            "eligible_pairs": len(symbols),
            "collected": 0,
            "failed": 0,
            "skipped": 0,
            "errors": [],
            "started_at": datetime.now(timezone.utc).isoformat(),
        }

        def fetch_one(item):
            return item, self._fetch_latest_closed_candle(
                item["symbol"],
                timeframe,
            )

        try:
            with ThreadPoolExecutor(
                max_workers=self.workers
            ) as executor:
                futures = [
                    executor.submit(fetch_one, item)
                    for item in symbols
                ]

                for future in as_completed(futures):
                    try:
                        item, candle_data = future.result()

                        if candle_data is None:
                            result["skipped"] += 1
                            continue

                        asset_symbol = self._database_asset_symbol(item)

                        asset = assets.get_by_symbol(asset_symbol)

                        if asset is None:
                            asset = assets.create(
                                symbol=asset_symbol,
                                name=item["base_asset"],
                                asset_type="cryptocurrency",
                                is_active=True,
                            )

                        market_data.save_candle(
                            asset_id=asset.id,
                            source_id=source.id,
                            timeframe=timeframe,
                            **candle_data,
                        )

                        result["collected"] += 1

                    except Exception as exc:
                        result["failed"] += 1

                        result["errors"].append(
                            f"{type(exc).__name__}: "
                            f"{str(exc)[:250]}"
                        )

                        logger.exception(
                            "Binance pair collection failed."
                        )

            source.last_success_at = datetime.now(timezone.utc)

            if result["failed"] and not result["collected"]:
                source.last_error_at = datetime.now(timezone.utc)

                result["status"] = "FAILED"

            elif result["failed"]:
                result["status"] = "PARTIAL"

            session.commit()

            result["finished_at"] = datetime.now(
                timezone.utc
            ).isoformat()

            return result

        except Exception:
            session.rollback()
            raise


__all__ = ["BinanceSpotCollector"]

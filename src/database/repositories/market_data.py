"""Repository for historical OHLCV market data."""

from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from src.database.models import MarketData
from src.database.repositories.base import BaseRepository


class MarketDataRepository(BaseRepository[MarketData]):
    def __init__(self, session: Session) -> None:
        super().__init__(session, MarketData)

    def get_candles(
        self,
        asset_id: int,
        timeframe: str,
        *,
        start: datetime | None = None,
        end: datetime | None = None,
        offset: int = 0,
        limit: int = 500,
    ) -> list[MarketData]:
        if offset < 0:
            raise ValueError("offset cannot be negative.")

        if limit < 1 or limit > 1000:
            raise ValueError("limit must be between 1 and 1000.")

        statement = select(MarketData).where(
            MarketData.asset_id == asset_id,
            MarketData.timeframe == timeframe,
        )

        if start is not None:
            statement = statement.where(
                MarketData.candle_open_time >= start
            )

        if end is not None:
            statement = statement.where(
                MarketData.candle_open_time <= end
            )

        statement = (
            statement
            .order_by(MarketData.candle_open_time.desc())
            .offset(offset)
            .limit(limit)
        )

        return list(self.session.scalars(statement).all())

    def save_candle(self, **values) -> MarketData:
        """Insert or update a candle using its natural unique key."""

        key_fields = (
            "asset_id",
            "timeframe",
            "candle_open_time",
        )

        missing = [
            field for field in key_fields
            if field not in values
        ]

        if missing:
            raise ValueError(
                f"Missing candle key fields: {missing}"
            )

        existing = self.get_one_by(
            **{field: values[field] for field in key_fields}
        )

        if existing is not None:
            return self.update(existing, **values)

        return self.create(**values)

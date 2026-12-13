
"""Repository for historical ETF flow metrics."""

from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from src.database.models import EtfFlow
from src.database.repositories.base import BaseRepository


class EtfFlowRepository(BaseRepository[EtfFlow]):
    """Persist and retrieve historical ETF flow records."""

    def __init__(self, session: Session) -> None:
        super().__init__(session, EtfFlow)

    def save_flow(self, **values) -> EtfFlow:
        """Insert or update an ETF record by ticker and timestamp."""

        required_fields = ("ticker", "observed_at")
        missing = [
            field for field in required_fields
            if field not in values
        ]

        if missing:
            raise ValueError(
                f"Missing ETF flow fields: {missing}"
            )

        ticker = values["ticker"]

        if not isinstance(ticker, str) or not ticker.strip():
            raise ValueError("ticker must be a non-empty string.")

        observed_at = values["observed_at"]

        if not isinstance(observed_at, datetime):
            raise ValueError("observed_at must be a datetime.")

        values["ticker"] = ticker.strip().upper()

        statement = select(EtfFlow).where(
            EtfFlow.ticker == values["ticker"],
            EtfFlow.observed_at == observed_at,
        )

        existing = self.session.scalars(
            statement.limit(1)
        ).first()

        if existing is not None:
            return self.update(existing, **values)

        return self.create(**values)

    def get_flow_history(
        self,
        ticker: str,
        *,
        start: datetime | None = None,
        end: datetime | None = None,
        limit: int = 500,
    ) -> list[EtfFlow]:
        """Return historical ETF records, newest first."""

        if not ticker or not ticker.strip():
            raise ValueError("ticker must be a non-empty string.")

        if limit < 1 or limit > 1000:
            raise ValueError(
                "limit must be between 1 and 1000."
            )

        statement = select(EtfFlow).where(
            EtfFlow.ticker == ticker.strip().upper()
        )

        if start is not None:
            statement = statement.where(
                EtfFlow.observed_at >= start
            )

        if end is not None:
            statement = statement.where(
                EtfFlow.observed_at <= end
            )

        statement = (
            statement
            .order_by(EtfFlow.observed_at.desc())
            .limit(limit)
        )

        return list(self.session.scalars(statement).all())

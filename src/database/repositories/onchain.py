"""Repository for historical on-chain metrics."""

from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from src.database.models import OnChainMetric
from src.database.repositories.base import BaseRepository


class OnChainMetricRepository(BaseRepository[OnChainMetric]):
    def __init__(self, session: Session) -> None:
        super().__init__(session, OnChainMetric)

    def save_metric(self, **values) -> OnChainMetric:
        """Insert or update an asset or network-level metric."""

        # Network-level metrics do not require an asset_id.
        values.setdefault("asset_id", None)

        key_fields = (
            "asset_id",
            "metric_name",
            "observed_at",
        )

        missing = [
            field for field in key_fields
            if field not in values
        ]

        if missing:
            raise ValueError(
                f"Missing metric key fields: {missing}"
            )

        statement = select(OnChainMetric).where(
            OnChainMetric.metric_name == values["metric_name"],
            OnChainMetric.observed_at == values["observed_at"],
        )

        asset_id = values["asset_id"]

        if asset_id is None:
            statement = statement.where(
                OnChainMetric.asset_id.is_(None)
            )
        else:
            statement = statement.where(
                OnChainMetric.asset_id == asset_id
            )

        existing = self.session.scalars(
            statement.limit(1)
        ).first()

        if existing is not None:
            return self.update(existing, **values)

        return self.create(**values)

    def get_metric_history(
        self,
        metric_name: str,
        *,
        asset_id: int | None = None,
        start: datetime | None = None,
        end: datetime | None = None,
        limit: int = 500,
    ) -> list[OnChainMetric]:
        if limit < 1 or limit > 1000:
            raise ValueError("limit must be between 1 and 1000.")

        statement = select(OnChainMetric).where(
            OnChainMetric.metric_name == metric_name
        )

        if asset_id is None:
            statement = statement.where(
                OnChainMetric.asset_id.is_(None)
            )
        else:
            statement = statement.where(
                OnChainMetric.asset_id == asset_id
            )

        if start is not None:
            statement = statement.where(
                OnChainMetric.observed_at >= start
            )

        if end is not None:
            statement = statement.where(
                OnChainMetric.observed_at <= end
            )

        statement = (
            statement
            .order_by(OnChainMetric.observed_at.desc())
            .limit(limit)
        )

        return list(self.session.scalars(statement).all())

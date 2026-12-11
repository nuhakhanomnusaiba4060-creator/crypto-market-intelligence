"""Repository for macroeconomic and financial indicators."""

from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from src.database.models import MacroData
from src.database.repositories.base import BaseRepository


class MacroDataRepository(BaseRepository[MacroData]):
    def __init__(self, session: Session) -> None:
        super().__init__(session, MacroData)

    def save_observation(self, **values) -> MacroData:
        """Insert or update an indicator observation."""

        key_fields = ("indicator", "observed_at")

        missing = [
            field for field in key_fields
            if field not in values
        ]

        if missing:
            raise ValueError(
                f"Missing macro key fields: {missing}"
            )

        existing = self.get_one_by(
            indicator=values["indicator"],
            observed_at=values["observed_at"],
        )

        if existing is not None:
            return self.update(existing, **values)

        return self.create(**values)

    def get_history(
        self,
        indicator: str,
        *,
        start: datetime | None = None,
        end: datetime | None = None,
        limit: int = 500,
    ) -> list[MacroData]:
        if limit < 1 or limit > 1000:
            raise ValueError("limit must be between 1 and 1000.")

        statement = select(MacroData).where(
            MacroData.indicator == indicator
        )

        if start is not None:
            statement = statement.where(
                MacroData.observed_at >= start
            )

        if end is not None:
            statement = statement.where(
                MacroData.observed_at <= end
            )

        statement = (
            statement
            .order_by(MacroData.observed_at.desc())
            .limit(limit)
        )

        return list(self.session.scalars(statement).all())

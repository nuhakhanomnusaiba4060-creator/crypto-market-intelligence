"""Repository for news articles."""

from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from src.database.models import News
from src.database.repositories.base import BaseRepository


class NewsRepository(BaseRepository[News]):
    def __init__(self, session: Session) -> None:
        super().__init__(session, News)

    def get_by_external_id(
        self,
        external_id: str,
    ) -> News | None:
        return self.get_one_by(external_id=external_id)

    def save_news(self, **values) -> News:
        """Update existing article or insert a new one."""

        external_id = values.get("external_id")

        if external_id is not None:
            existing = self.get_by_external_id(external_id)

            if existing is not None:
                return self.update(existing, **values)

        return self.create(**values)

    def list_published(
        self,
        *,
        start: datetime | None = None,
        end: datetime | None = None,
        offset: int = 0,
        limit: int = 100,
    ) -> list[News]:
        if offset < 0:
            raise ValueError("offset cannot be negative.")

        if limit < 1 or limit > 1000:
            raise ValueError("limit must be between 1 and 1000.")

        statement = select(News)

        if start is not None:
            statement = statement.where(
                News.published_at >= start
            )

        if end is not None:
            statement = statement.where(
                News.published_at <= end
            )

        statement = (
            statement
            .order_by(News.published_at.desc())
            .offset(offset)
            .limit(limit)
        )

        return list(self.session.scalars(statement).all())

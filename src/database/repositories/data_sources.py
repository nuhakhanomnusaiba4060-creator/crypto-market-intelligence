"""Repository for external data providers."""

from sqlalchemy.orm import Session

from src.database.models import DataSource
from src.database.repositories.base import BaseRepository


class DataSourceRepository(BaseRepository[DataSource]):
    def __init__(self, session: Session) -> None:
        super().__init__(session, DataSource)

    def get_by_key(self, source_key: str) -> DataSource | None:
        return self.get_one_by(source_key=source_key)

    def list_active(self, *, limit: int = 100) -> list[DataSource]:
        return self.list_records(
            limit=limit,
            is_active=True,
            order_by="name",
        )

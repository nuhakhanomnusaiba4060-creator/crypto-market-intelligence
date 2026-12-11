"""Repository for cryptocurrency and tracked assets."""

from sqlalchemy.orm import Session

from src.database.models import Asset
from src.database.repositories.base import BaseRepository


class AssetRepository(BaseRepository[Asset]):
    def __init__(self, session: Session) -> None:
        super().__init__(session, Asset)

    def get_by_symbol(self, symbol: str) -> Asset | None:
        return self.get_one_by(symbol=symbol.upper())

    def list_active(
        self,
        *,
        offset: int = 0,
        limit: int = 100,
    ) -> list[Asset]:
        return self.list_records(
            offset=offset,
            limit=limit,
            is_active=True,
            order_by="symbol",
        )

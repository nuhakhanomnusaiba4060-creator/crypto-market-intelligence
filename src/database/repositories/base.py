"""Generic SQLAlchemy repository operations."""

from __future__ import annotations

from typing import Any, Generic, TypeVar

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from src.database.base import Base

ModelType = TypeVar("ModelType", bound=Base)


class BaseRepository(Generic[ModelType]):
    """Common CRUD operations for SQLAlchemy models.

    The repository never commits transactions automatically.
    Transaction ownership remains with the calling service.
    """

    def __init__(
        self,
        session: Session,
        model: type[ModelType],
    ) -> None:
        self.session = session
        self.model = model

    def create(self, **values: Any) -> ModelType:
        """Add a new record and flush it."""

        record = self.model(**values)
        self.session.add(record)
        self.session.flush()
        return record

    def get_by_id(self, record_id: int) -> ModelType | None:
        """Find a record by primary key."""

        return self.session.get(self.model, record_id)

    def get_one_by(self, **filters: Any) -> ModelType | None:
        """Find the first record matching exact field values."""

        statement = select(self.model)

        for field, value in filters.items():
            if not hasattr(self.model, field):
                raise ValueError(f"Unknown model field: {field}")

            statement = statement.where(
                getattr(self.model, field) == value
            )

        return self.session.scalars(statement.limit(1)).first()

    def list_records(
        self,
        *,
        offset: int = 0,
        limit: int = 100,
        order_by: str = "id",
        descending: bool = False,
        **filters: Any,
    ) -> list[ModelType]:
        """Return paginated records with exact filters."""

        if offset < 0:
            raise ValueError("offset cannot be negative.")

        if limit < 1 or limit > 1000:
            raise ValueError("limit must be between 1 and 1000.")

        if not hasattr(self.model, order_by):
            raise ValueError(f"Unknown order field: {order_by}")

        statement = select(self.model)

        for field, value in filters.items():
            if not hasattr(self.model, field):
                raise ValueError(f"Unknown model field: {field}")

            statement = statement.where(
                getattr(self.model, field) == value
            )

        sort_column = getattr(self.model, order_by)

        statement = statement.order_by(
            sort_column.desc() if descending else sort_column.asc()
        )

        statement = statement.offset(offset).limit(limit)

        return list(self.session.scalars(statement).all())

    def count(self, **filters: Any) -> int:
        """Count records matching optional exact filters."""

        statement = select(func.count()).select_from(self.model)

        for field, value in filters.items():
            if not hasattr(self.model, field):
                raise ValueError(f"Unknown model field: {field}")

            statement = statement.where(
                getattr(self.model, field) == value
            )

        return int(self.session.scalar(statement) or 0)

    def update(
        self,
        record: ModelType,
        **values: Any,
    ) -> ModelType:
        """Update an existing model instance."""

        for field, value in values.items():
            if not hasattr(self.model, field):
                raise ValueError(f"Unknown model field: {field}")

            if field == "id":
                raise ValueError("Primary key updates are not allowed.")

            setattr(record, field, value)

        self.session.flush()
        return record

    def delete(self, record: ModelType) -> None:
        """Delete a record and flush the change."""

        self.session.delete(record)
        self.session.flush()

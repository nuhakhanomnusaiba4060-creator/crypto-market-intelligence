"""Initial SQLAlchemy models for Crypto Market Intelligence."""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    JSON,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from src.database.base import Base


def utc_now() -> datetime:
    """Return the current timezone-aware UTC timestamp."""

    return datetime.now(timezone.utc)


class Asset(Base):
    """Identifies a cryptocurrency or other tracked market asset."""

    __tablename__ = "assets"

    __table_args__ = (
        UniqueConstraint("symbol", name="uq_assets_symbol"),
        Index("ix_assets_name", "name"),
        Index("ix_assets_is_active", "is_active"),
    )

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=True,
    )
    symbol: Mapped[str] = mapped_column(
        String(40),
        nullable=False,
    )
    name: Mapped[str] = mapped_column(
        String(160),
        nullable=False,
    )
    asset_type: Mapped[str] = mapped_column(
        String(40),
        nullable=False,
        default="cryptocurrency",
    )
    network: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True,
    )
    contract_address: Mapped[str | None] = mapped_column(
        String(200),
        nullable=True,
    )
    coingecko_id: Mapped[str | None] = mapped_column(
        String(160),
        nullable=True,
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
        onupdate=utc_now,
    )


class DataSource(Base):
    """Tracks external APIs and other data providers."""

    __tablename__ = "data_sources"

    __table_args__ = (
        UniqueConstraint("source_key", name="uq_data_sources_key"),
        Index("ix_data_sources_type", "source_type"),
        Index("ix_data_sources_active", "is_active"),
    )

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=True,
    )
    source_key: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )
    name: Mapped[str] = mapped_column(
        String(160),
        nullable=False,
    )
    source_type: Mapped[str] = mapped_column(
        String(60),
        nullable=False,
    )
    base_url: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
    )
    rate_limit_per_minute: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
    )
    last_success_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    last_error_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    config: Mapped[dict | None] = mapped_column(
        JSON,
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
    )


class MarketData(Base):
    """Stores historical OHLCV market candles."""

    __tablename__ = "market_data"

    __table_args__ = (
        UniqueConstraint(
            "asset_id",
            "timeframe",
            "candle_open_time",
            name="uq_market_data_asset_timeframe_open",
        ),
        CheckConstraint(
            "high_price >= low_price",
            name="ck_market_data_high_gte_low",
        ),
        CheckConstraint(
            "volume >= 0",
            name="ck_market_data_volume_nonnegative",
        ),
        CheckConstraint(
            "open_price > 0 AND high_price > 0 "
            "AND low_price > 0 AND close_price > 0",
            name="ck_market_data_prices_positive",
        ),
        Index(
            "ix_market_data_asset_time",
            "asset_id",
            "candle_open_time",
        ),
        Index(
            "ix_market_data_timeframe_time",
            "timeframe",
            "candle_open_time",
        ),
    )

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=True,
    )
    asset_id: Mapped[int] = mapped_column(
        ForeignKey("assets.id", ondelete="CASCADE"),
        nullable=False,
    )
    source_id: Mapped[int | None] = mapped_column(
        ForeignKey("data_sources.id", ondelete="SET NULL"),
        nullable=True,
    )
    timeframe: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
    )
    open_price: Mapped[float] = mapped_column(
        Numeric(28, 12),
        nullable=False,
    )
    high_price: Mapped[float] = mapped_column(
        Numeric(28, 12),
        nullable=False,
    )
    low_price: Mapped[float] = mapped_column(
        Numeric(28, 12),
        nullable=False,
    )
    close_price: Mapped[float] = mapped_column(
        Numeric(28, 12),
        nullable=False,
    )
    volume: Mapped[float] = mapped_column(
        Numeric(32, 12),
        nullable=False,
    )
    quote_volume: Mapped[float | None] = mapped_column(
        Numeric(32, 12),
        nullable=True,
    )
    trade_count: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
    )
    candle_open_time: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )
    candle_close_time: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
    )


class News(Base):
    """Stores crypto, financial, regulatory and macro news."""

    __tablename__ = "news"

    __table_args__ = (
        UniqueConstraint(
            "external_id",
            name="uq_news_external_id",
        ),
        Index("ix_news_published_at", "published_at"),
        Index("ix_news_category_published", "category", "published_at"),
        Index("ix_news_source_id", "source_id"),
    )

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=True,
    )
    source_id: Mapped[int | None] = mapped_column(
        ForeignKey("data_sources.id", ondelete="SET NULL"),
        nullable=True,
    )
    external_id: Mapped[str | None] = mapped_column(
        String(250),
        nullable=True,
    )
    title: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )
    content: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )
    url: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )
    category: Mapped[str] = mapped_column(
        String(80),
        nullable=False,
        default="general",
    )
    language: Mapped[str | None] = mapped_column(
        String(20),
        nullable=True,
    )
    sentiment_score: Mapped[float | None] = mapped_column(
        Numeric(8, 5),
        nullable=True,
    )
    published_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    fetched_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
    )


class OnChainMetric(Base):
    """Stores timestamped blockchain and protocol metrics."""

    __tablename__ = "onchain_metrics"

    __table_args__ = (
        UniqueConstraint(
            "asset_id",
            "metric_name",
            "observed_at",
            name="uq_onchain_asset_metric_time",
        ),
        Index(
            "ix_onchain_asset_observed",
            "asset_id",
            "observed_at",
        ),
        Index(
            "ix_onchain_metric_observed",
            "metric_name",
            "observed_at",
        ),
    )

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=True,
    )
    asset_id: Mapped[int | None] = mapped_column(
        ForeignKey("assets.id", ondelete="SET NULL"),
        nullable=True,
    )
    source_id: Mapped[int | None] = mapped_column(
        ForeignKey("data_sources.id", ondelete="SET NULL"),
        nullable=True,
    )
    network: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True,
    )
    metric_name: Mapped[str] = mapped_column(
        String(120),
        nullable=False,
    )
    metric_value: Mapped[float] = mapped_column(
        Numeric(32, 12),
        nullable=False,
    )
    unit: Mapped[str | None] = mapped_column(
        String(60),
        nullable=True,
    )
    observed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )
    payload: Mapped[dict | None] = mapped_column(
        JSON,
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
    )


class MacroData(Base):
    """Stores timestamped macroeconomic and financial indicators."""

    __tablename__ = "macro_data"

    __table_args__ = (
        UniqueConstraint(
            "indicator",
            "observed_at",
            name="uq_macro_indicator_time",
        ),
        Index(
            "ix_macro_indicator_observed",
            "indicator",
            "observed_at",
        ),
    )

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=True,
    )
    source_id: Mapped[int | None] = mapped_column(
        ForeignKey("data_sources.id", ondelete="SET NULL"),
        nullable=True,
    )
    indicator: Mapped[str] = mapped_column(
        String(120),
        nullable=False,
    )
    value: Mapped[float] = mapped_column(
        Numeric(32, 12),
        nullable=False,
    )
    unit: Mapped[str | None] = mapped_column(
        String(60),
        nullable=True,
    )
    region: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True,
    )
    observed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )
    payload: Mapped[dict | None] = mapped_column(
        JSON,
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
    )

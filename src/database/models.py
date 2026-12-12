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

"""initial database schema

Revision ID: 741aae6caef0
Revises: 
Create Date: 2026-12-11 20:31:59.449170

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '741aae6caef0'
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    # ### commands auto generated by Alembic - please adjust! ###
    op.create_table('assets',
    sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
    sa.Column('symbol', sa.String(length=40), nullable=False),
    sa.Column('name', sa.String(length=160), nullable=False),
    sa.Column('asset_type', sa.String(length=40), nullable=False),
    sa.Column('network', sa.String(length=100), nullable=True),
    sa.Column('contract_address', sa.String(length=200), nullable=True),
    sa.Column('coingecko_id', sa.String(length=160), nullable=True),
    sa.Column('is_active', sa.Boolean(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('symbol', name='uq_assets_symbol')
    )
    op.create_index('ix_assets_is_active', 'assets', ['is_active'], unique=False)
    op.create_index('ix_assets_name', 'assets', ['name'], unique=False)
    op.create_table('data_sources',
    sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
    sa.Column('source_key', sa.String(length=100), nullable=False),
    sa.Column('name', sa.String(length=160), nullable=False),
    sa.Column('source_type', sa.String(length=60), nullable=False),
    sa.Column('base_url', sa.Text(), nullable=True),
    sa.Column('is_active', sa.Boolean(), nullable=False),
    sa.Column('rate_limit_per_minute', sa.Integer(), nullable=True),
    sa.Column('last_success_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('last_error_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('config', sa.JSON(), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('source_key', name='uq_data_sources_key')
    )
    op.create_index('ix_data_sources_active', 'data_sources', ['is_active'], unique=False)
    op.create_index('ix_data_sources_type', 'data_sources', ['source_type'], unique=False)
    op.create_table('macro_data',
    sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
    sa.Column('source_id', sa.Integer(), nullable=True),
    sa.Column('indicator', sa.String(length=120), nullable=False),
    sa.Column('value', sa.Numeric(precision=32, scale=12), nullable=False),
    sa.Column('unit', sa.String(length=60), nullable=True),
    sa.Column('region', sa.String(length=100), nullable=True),
    sa.Column('observed_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('payload', sa.JSON(), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.ForeignKeyConstraint(['source_id'], ['data_sources.id'], ondelete='SET NULL'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('indicator', 'observed_at', name='uq_macro_indicator_time')
    )
    op.create_index('ix_macro_indicator_observed', 'macro_data', ['indicator', 'observed_at'], unique=False)
    op.create_table('market_data',
    sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
    sa.Column('asset_id', sa.Integer(), nullable=False),
    sa.Column('source_id', sa.Integer(), nullable=True),
    sa.Column('timeframe', sa.String(length=20), nullable=False),
    sa.Column('open_price', sa.Numeric(precision=28, scale=12), nullable=False),
    sa.Column('high_price', sa.Numeric(precision=28, scale=12), nullable=False),
    sa.Column('low_price', sa.Numeric(precision=28, scale=12), nullable=False),
    sa.Column('close_price', sa.Numeric(precision=28, scale=12), nullable=False),
    sa.Column('volume', sa.Numeric(precision=32, scale=12), nullable=False),
    sa.Column('quote_volume', sa.Numeric(precision=32, scale=12), nullable=True),
    sa.Column('trade_count', sa.Integer(), nullable=True),
    sa.Column('candle_open_time', sa.DateTime(timezone=True), nullable=False),
    sa.Column('candle_close_time', sa.DateTime(timezone=True), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.CheckConstraint('high_price >= low_price', name='ck_market_data_high_gte_low'),
    sa.CheckConstraint('open_price > 0 AND high_price > 0 AND low_price > 0 AND close_price > 0', name='ck_market_data_prices_positive'),
    sa.CheckConstraint('volume >= 0', name='ck_market_data_volume_nonnegative'),
    sa.ForeignKeyConstraint(['asset_id'], ['assets.id'], ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['source_id'], ['data_sources.id'], ondelete='SET NULL'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('asset_id', 'timeframe', 'candle_open_time', name='uq_market_data_asset_timeframe_open')
    )
    op.create_index('ix_market_data_asset_time', 'market_data', ['asset_id', 'candle_open_time'], unique=False)
    op.create_index('ix_market_data_timeframe_time', 'market_data', ['timeframe', 'candle_open_time'], unique=False)
    op.create_table('news',
    sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
    sa.Column('source_id', sa.Integer(), nullable=True),
    sa.Column('external_id', sa.String(length=250), nullable=True),
    sa.Column('title', sa.Text(), nullable=False),
    sa.Column('content', sa.Text(), nullable=True),
    sa.Column('url', sa.Text(), nullable=True),
    sa.Column('category', sa.String(length=80), nullable=False),
    sa.Column('language', sa.String(length=20), nullable=True),
    sa.Column('sentiment_score', sa.Numeric(precision=8, scale=5), nullable=True),
    sa.Column('published_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('fetched_at', sa.DateTime(timezone=True), nullable=False),
    sa.ForeignKeyConstraint(['source_id'], ['data_sources.id'], ondelete='SET NULL'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('external_id', name='uq_news_external_id')
    )
    op.create_index('ix_news_category_published', 'news', ['category', 'published_at'], unique=False)
    op.create_index('ix_news_published_at', 'news', ['published_at'], unique=False)
    op.create_index('ix_news_source_id', 'news', ['source_id'], unique=False)
    op.create_table('onchain_metrics',
    sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
    sa.Column('asset_id', sa.Integer(), nullable=True),
    sa.Column('source_id', sa.Integer(), nullable=True),
    sa.Column('network', sa.String(length=100), nullable=True),
    sa.Column('metric_name', sa.String(length=120), nullable=False),
    sa.Column('metric_value', sa.Numeric(precision=32, scale=12), nullable=False),
    sa.Column('unit', sa.String(length=60), nullable=True),
    sa.Column('observed_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('payload', sa.JSON(), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.ForeignKeyConstraint(['asset_id'], ['assets.id'], ondelete='SET NULL'),
    sa.ForeignKeyConstraint(['source_id'], ['data_sources.id'], ondelete='SET NULL'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('asset_id', 'metric_name', 'observed_at', name='uq_onchain_asset_metric_time')
    )
    op.create_index('ix_onchain_asset_observed', 'onchain_metrics', ['asset_id', 'observed_at'], unique=False)
    op.create_index('ix_onchain_metric_observed', 'onchain_metrics', ['metric_name', 'observed_at'], unique=False)
    # ### end Alembic commands ###


def downgrade() -> None:
    """Downgrade schema."""
    # ### commands auto generated by Alembic - please adjust! ###
    op.drop_index('ix_onchain_metric_observed', table_name='onchain_metrics')
    op.drop_index('ix_onchain_asset_observed', table_name='onchain_metrics')
    op.drop_table('onchain_metrics')
    op.drop_index('ix_news_source_id', table_name='news')
    op.drop_index('ix_news_published_at', table_name='news')
    op.drop_index('ix_news_category_published', table_name='news')
    op.drop_table('news')
    op.drop_index('ix_market_data_timeframe_time', table_name='market_data')
    op.drop_index('ix_market_data_asset_time', table_name='market_data')
    op.drop_table('market_data')
    op.drop_index('ix_macro_indicator_observed', table_name='macro_data')
    op.drop_table('macro_data')
    op.drop_index('ix_data_sources_type', table_name='data_sources')
    op.drop_index('ix_data_sources_active', table_name='data_sources')
    op.drop_table('data_sources')
    op.drop_index('ix_assets_name', table_name='assets')
    op.drop_index('ix_assets_is_active', table_name='assets')
    op.drop_table('assets')
    # ### end Alembic commands ###
    

from datetime import datetime, timezone

from sqlalchemy import (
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


def _task29_utc_now() -> datetime:
    return datetime.now(timezone.utc)


# ============================================================
# TASK 2.9 — COMPLETE PROJECT DATABASE REQUIREMENTS
# Existing models and tables must remain unchanged.
# ============================================================


class MarketSnapshot(Base):
    __tablename__ = "market_snapshots"
    __table_args__ = (
        UniqueConstraint(
            "asset_id", "timeframe", "observed_at",
            name="uq_market_snapshot_asset_time",
        ),
        Index("ix_market_snapshots_asset_time", "asset_id", "observed_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    asset_id: Mapped[int] = mapped_column(
        ForeignKey("assets.id", ondelete="CASCADE"), nullable=False
    )
    source_id: Mapped[int | None] = mapped_column(
        ForeignKey("data_sources.id", ondelete="SET NULL")
    )
    timeframe: Mapped[str] = mapped_column(String(20), nullable=False)
    price: Mapped[float] = mapped_column(Numeric(28, 12), nullable=False)
    volume: Mapped[float] = mapped_column(Numeric(32, 12), nullable=False)
    market_cap: Mapped[float | None] = mapped_column(Numeric(32, 12))
    observed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    payload: Mapped[dict | None] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_task29_utc_now, nullable=False
    )


class StablecoinMetric(Base):
    __tablename__ = "stablecoin_metrics"
    __table_args__ = (
        UniqueConstraint(
            "stablecoin", "chain", "observed_at",
            name="uq_stablecoin_chain_observed",
        ),
        Index("ix_stablecoin_metrics_observed", "observed_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    source_id: Mapped[int | None] = mapped_column(
        ForeignKey("data_sources.id", ondelete="SET NULL")
    )
    stablecoin: Mapped[str] = mapped_column(String(80), nullable=False)
    chain: Mapped[str | None] = mapped_column(String(100))
    circulating_supply: Mapped[float | None] = mapped_column(Numeric(32, 12))
    market_cap: Mapped[float | None] = mapped_column(Numeric(32, 12))
    peg_price: Mapped[float | None] = mapped_column(Numeric(28, 12))
    observed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    payload: Mapped[dict | None] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_task29_utc_now, nullable=False
    )


class DefiMetric(Base):
    __tablename__ = "defi_metrics"
    __table_args__ = (
        UniqueConstraint(
            "protocol", "chain", "observed_at",
            name="uq_defi_protocol_chain_observed",
        ),
        Index("ix_defi_metrics_protocol_time", "protocol", "observed_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    source_id: Mapped[int | None] = mapped_column(
        ForeignKey("data_sources.id", ondelete="SET NULL")
    )
    protocol: Mapped[str] = mapped_column(String(160), nullable=False)
    chain: Mapped[str | None] = mapped_column(String(100))
    tvl: Mapped[float | None] = mapped_column(Numeric(32, 12))
    fees: Mapped[float | None] = mapped_column(Numeric(32, 12))
    revenue: Mapped[float | None] = mapped_column(Numeric(32, 12))
    period: Mapped[str | None] = mapped_column(String(30))
    observed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    payload: Mapped[dict | None] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_task29_utc_now, nullable=False
    )


class ExchangeFlow(Base):
    __tablename__ = "exchange_flows"
    __table_args__ = (
        Index("ix_exchange_flows_asset_time", "asset_id", "observed_at"),
        Index("ix_exchange_flows_exchange_time", "exchange", "observed_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    asset_id: Mapped[int | None] = mapped_column(
        ForeignKey("assets.id", ondelete="SET NULL")
    )
    source_id: Mapped[int | None] = mapped_column(
        ForeignKey("data_sources.id", ondelete="SET NULL")
    )
    exchange: Mapped[str] = mapped_column(String(120), nullable=False)
    asset_symbol: Mapped[str | None] = mapped_column(String(40))
    inflow: Mapped[float | None] = mapped_column(Numeric(32, 12))
    outflow: Mapped[float | None] = mapped_column(Numeric(32, 12))
    net_flow: Mapped[float | None] = mapped_column(Numeric(32, 12))
    observed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    payload: Mapped[dict | None] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_task29_utc_now, nullable=False
    )


class MacroMetric(Base):
    __tablename__ = "macro_metrics"
    __table_args__ = (
        UniqueConstraint(
            "indicator", "region", "observed_at",
            name="uq_macro_metrics_indicator_region_time",
        ),
        Index("ix_macro_metrics_indicator_time", "indicator", "observed_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    source_id: Mapped[int | None] = mapped_column(
        ForeignKey("data_sources.id", ondelete="SET NULL")
    )
    indicator: Mapped[str] = mapped_column(String(120), nullable=False)
    value: Mapped[float] = mapped_column(Numeric(32, 12), nullable=False)
    unit: Mapped[str | None] = mapped_column(String(60))
    region: Mapped[str] = mapped_column(
        String(100), nullable=False, default="global"
    )
    observed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    payload: Mapped[dict | None] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_task29_utc_now, nullable=False
    )


class EtfFlow(Base):
    __tablename__ = "etf_flows"
    __table_args__ = (
        UniqueConstraint("ticker", "observed_at", name="uq_etf_ticker_observed"),
        Index("ix_etf_flows_observed", "observed_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    source_id: Mapped[int | None] = mapped_column(
        ForeignKey("data_sources.id", ondelete="SET NULL")
    )
    ticker: Mapped[str] = mapped_column(String(40), nullable=False)
    asset_symbol: Mapped[str | None] = mapped_column(String(40))
    net_flow: Mapped[float | None] = mapped_column(Numeric(32, 12))
    inflow: Mapped[float | None] = mapped_column(Numeric(32, 12))
    outflow: Mapped[float | None] = mapped_column(Numeric(32, 12))
    aum: Mapped[float | None] = mapped_column(Numeric(32, 12))
    observed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    payload: Mapped[dict | None] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_task29_utc_now, nullable=False
    )


class SentimentMetric(Base):
    __tablename__ = "sentiment_metrics"
    __table_args__ = (
        UniqueConstraint(
            "metric_name", "observed_at",
            name="uq_sentiment_metric_observed",
        ),
        CheckConstraint(
            "score IS NULL OR (score >= 0 AND score <= 100)",
            name="ck_sentiment_score_range",
        ),
        Index("ix_sentiment_metrics_observed", "observed_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    source_id: Mapped[int | None] = mapped_column(
        ForeignKey("data_sources.id", ondelete="SET NULL")
    )
    metric_name: Mapped[str] = mapped_column(String(120), nullable=False)
    score: Mapped[float | None] = mapped_column(Numeric(8, 4))
    classification: Mapped[str | None] = mapped_column(String(80))
    observed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    payload: Mapped[dict | None] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_task29_utc_now, nullable=False
    )


class CycleMetric(Base):
    __tablename__ = "cycle_metrics"
    __table_args__ = (
        UniqueConstraint(
            "metric_name", "observed_at",
            name="uq_cycle_metric_observed",
        ),
        Index("ix_cycle_metrics_observed", "observed_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    source_id: Mapped[int | None] = mapped_column(
        ForeignKey("data_sources.id", ondelete="SET NULL")
    )
    metric_name: Mapped[str] = mapped_column(String(120), nullable=False)
    value: Mapped[float] = mapped_column(Numeric(32, 12), nullable=False)
    zone: Mapped[str | None] = mapped_column(String(80))
    observed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    payload: Mapped[dict | None] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_task29_utc_now, nullable=False
    )


class NewsArticle(Base):
    __tablename__ = "news_articles"
    __table_args__ = (
        UniqueConstraint(
            "source_id", "external_id",
            name="uq_news_article_source_external",
        ),
        Index("ix_news_articles_published", "published_at"),
        Index("ix_news_articles_category_published", "category", "published_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    source_id: Mapped[int | None] = mapped_column(
        ForeignKey("data_sources.id", ondelete="SET NULL")
    )
    external_id: Mapped[str | None] = mapped_column(String(250))
    title: Mapped[str] = mapped_column(Text, nullable=False)
    content: Mapped[str | None] = mapped_column(Text)
    url: Mapped[str | None] = mapped_column(Text)
    category: Mapped[str] = mapped_column(
        String(80), nullable=False, default="general"
    )
    language: Mapped[str | None] = mapped_column(String(20))
    sentiment_score: Mapped[float | None] = mapped_column(Numeric(8, 5))
    reliability_score: Mapped[float | None] = mapped_column(Numeric(8, 5))
    impact_score: Mapped[float | None] = mapped_column(Numeric(8, 5))
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    fetched_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_task29_utc_now, nullable=False
    )
    payload: Mapped[dict | None] = mapped_column(JSON)


class RiskAssessment(Base):
    __tablename__ = "risk_assessments"
    __table_args__ = (
        CheckConstraint(
            "risk_score >= 0 AND risk_score <= 100",
            name="ck_risk_assessment_score_range",
        ),
        Index("ix_risk_assessments_assessed_at", "assessed_at"),
        Index("ix_risk_assessments_level_time", "risk_level", "assessed_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    risk_score: Mapped[float] = mapped_column(Numeric(8, 4), nullable=False)
    risk_level: Mapped[str] = mapped_column(String(40), nullable=False)
    summary: Mapped[str | None] = mapped_column(Text)
    components: Mapped[dict | None] = mapped_column(JSON)
    assessed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    engine_version: Mapped[str | None] = mapped_column(String(40))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_task29_utc_now, nullable=False
    )


class MarketSignal(Base):
    __tablename__ = "market_signals"
    __table_args__ = (
        Index("ix_market_signals_decision_time", "decision", "created_at"),
        Index("ix_market_signals_asset_time", "asset_id", "created_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    asset_id: Mapped[int | None] = mapped_column(
        ForeignKey("assets.id", ondelete="SET NULL")
    )
    risk_assessment_id: Mapped[int | None] = mapped_column(
        ForeignKey("risk_assessments.id", ondelete="SET NULL")
    )
    decision: Mapped[str] = mapped_column(String(30), nullable=False)
    confidence: Mapped[float | None] = mapped_column(Numeric(8, 4))
    rationale: Mapped[str | None] = mapped_column(Text)
    supporting_data: Mapped[dict | None] = mapped_column(JSON)
    target_data: Mapped[dict | None] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_task29_utc_now, nullable=False
    )


class CollectionLog(Base):
    __tablename__ = "collection_logs"
    __table_args__ = (
        Index("ix_collection_logs_source_started", "source_id", "started_at"),
        Index("ix_collection_logs_status_started", "status", "started_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    source_id: Mapped[int | None] = mapped_column(
        ForeignKey("data_sources.id", ondelete="SET NULL")
    )
    dataset: Mapped[str] = mapped_column(String(120), nullable=False)
    status: Mapped[str] = mapped_column(String(30), nullable=False)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    records_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    error_message: Mapped[str | None] = mapped_column(Text)
    details: Mapped[dict | None] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_task29_utc_now, nullable=False
    )


class DataQualityLog(Base):
    __tablename__ = "data_quality_logs"
    __table_args__ = (
        Index("ix_data_quality_dataset_checked", "dataset", "checked_at"),
        Index("ix_data_quality_status_checked", "status", "checked_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    dataset: Mapped[str] = mapped_column(String(120), nullable=False)
    status: Mapped[str] = mapped_column(String(30), nullable=False)
    severity: Mapped[str] = mapped_column(
        String(30), nullable=False, default="info"
    )
    check_name: Mapped[str] = mapped_column(String(120), nullable=False)
    message: Mapped[str | None] = mapped_column(Text)
    records_checked: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    records_failed: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    checked_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    details: Mapped[dict | None] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_task29_utc_now, nullable=False
    )

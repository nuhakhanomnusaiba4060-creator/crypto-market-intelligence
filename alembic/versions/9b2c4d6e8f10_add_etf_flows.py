
"""Add ETF flow historical records.

Revision ID: 9b2c4d6e8f10
Revises: 741aae6caef0
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "9b2c4d6e8f10"
down_revision: Union[str, Sequence[str], None] = "741aae6caef0"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "etf_flows",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("source_id", sa.Integer(), nullable=True),
        sa.Column("ticker", sa.String(length=40), nullable=False),
        sa.Column("asset_symbol", sa.String(length=40), nullable=True),
        sa.Column("net_flow", sa.Numeric(32, 12), nullable=True),
        sa.Column("inflow", sa.Numeric(32, 12), nullable=True),
        sa.Column("outflow", sa.Numeric(32, 12), nullable=True),
        sa.Column("aum", sa.Numeric(32, 12), nullable=True),
        sa.Column(
            "observed_at",
            sa.DateTime(timezone=True),
            nullable=False,
        ),
        sa.Column("payload", sa.JSON(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["source_id"],
            ["data_sources.id"],
            ondelete="SET NULL",
        ),
        sa.UniqueConstraint(
            "ticker",
            "observed_at",
            name="uq_etf_ticker_observed",
        ),
    )

    op.create_index(
        "ix_etf_flows_observed",
        "etf_flows",
        ["observed_at"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(
        "ix_etf_flows_observed",
        table_name="etf_flows",
    )
    op.drop_table("etf_flows")

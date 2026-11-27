"""Add the user's watchlist, independent of investments and market data."""

import sqlalchemy as sa
from alembic import op

revision = "4da15f80c7e2"
down_revision = "8f6fa1b2c49e"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "watchlist_entries",
        sa.Column("user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("market", sa.String(9), primary_key=True),
        sa.Column("symbol", sa.String(24), primary_key=True),
        sa.CheckConstraint(
            "market IN ('B3', 'NASDAQ', 'NYSE', 'NYSE_ARCA')",
            name="ck_watchlist_market",
        ),
        sa.CheckConstraint(
            "length(symbol) BETWEEN 1 AND 24 AND substr(symbol, 1, 1) GLOB '[A-Z0-9]' "
            "AND symbol NOT GLOB '*[^A-Z0-9.-]*'",
            name="ck_watchlist_symbol",
        ),
    )


def downgrade():
    if op.get_bind().execute(sa.text("SELECT 1 FROM watchlist_entries LIMIT 1")).first():
        raise RuntimeError("Downgrade would discard watchlist entries")
    op.drop_table("watchlist_entries")

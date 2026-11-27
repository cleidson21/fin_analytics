from sqlalchemy import CheckConstraint, Column, ForeignKey, String, Table, Uuid

from backend.database.base import Base


watchlist_entries = Table(
    "watchlist_entries",
    Base.metadata,
    Column("user_id", Uuid, ForeignKey("users.id", ondelete="CASCADE"), primary_key=True),
    Column("market", String(9), primary_key=True),
    Column("symbol", String(24), primary_key=True),
    CheckConstraint(
        "market IN ('B3', 'NASDAQ', 'NYSE', 'NYSE_ARCA')",
        name="ck_watchlist_market",
    ),
    CheckConstraint(
        "length(symbol) BETWEEN 1 AND 24 AND substr(symbol, 1, 1) GLOB '[A-Z0-9]' "
        "AND symbol NOT GLOB '*[^A-Z0-9.-]*'",
        name="ck_watchlist_symbol",
    ),
)

from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Path, Response
from pydantic import BaseModel, ConfigDict, StringConstraints
from sqlalchemy import delete, select, text
from sqlalchemy.dialects.sqlite import insert
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from backend.api.dependencies.auth import get_current_user
from backend.api.dependencies.database import get_db_session
from backend.application.dtos.user_response_dto import UserResponseDTO
from backend.infrastructure.persistence.watchlist_tables import watchlist_entries

router = APIRouter(prefix="/watchlist", tags=["Watchlist"])

Market = Literal["B3", "NASDAQ", "NYSE", "NYSE_ARCA"]
SYMBOL_PATTERN = r"^[A-Z0-9][A-Z0-9.\-]{0,23}$"
Symbol = Annotated[str, StringConstraints(pattern=SYMBOL_PATTERN, max_length=24)]
CurrentUser = Annotated[UserResponseDTO, Depends(get_current_user)]


class WatchlistEntry(BaseModel):
    model_config = ConfigDict(extra="forbid")

    market: Market
    symbol: Symbol


async def available_watchlist_session(
    _user: CurrentUser,
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> AsyncSession:
    # Deployable before the additive migration. Authentication runs before this probe.
    try:
        available = await session.scalar(
            text("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'watchlist_entries'")
        )
    except SQLAlchemyError:
        raise HTTPException(503, detail="Lista de acompanhamento indisponível") from None
    if available is None:
        raise HTTPException(503, detail={"code": "WATCHLIST_SCHEMA_PENDING"})
    return session


WatchlistSession = Annotated[AsyncSession, Depends(available_watchlist_session)]


@router.get("")
async def list_entries(user: CurrentUser, session: WatchlistSession) -> list[WatchlistEntry]:
    table = watchlist_entries
    try:
        rows = await session.execute(
            select(table.c.market, table.c.symbol)
            .where(table.c.user_id == user.id)
            .order_by(table.c.symbol, table.c.market)
        )
        return [WatchlistEntry(market=row.market, symbol=row.symbol) for row in rows]
    except SQLAlchemyError:
        raise HTTPException(503, detail="Lista de acompanhamento indisponível") from None


@router.put("", status_code=204)
async def add_entry(entry: WatchlistEntry, user: CurrentUser, session: WatchlistSession) -> Response:
    table = watchlist_entries
    statement = insert(table).values(user_id=user.id, market=entry.market, symbol=entry.symbol)
    statement = statement.on_conflict_do_nothing(index_elements=list(table.primary_key.columns))
    try:
        await session.execute(statement)
        await session.commit()
    except SQLAlchemyError:
        raise HTTPException(503, detail="Lista de acompanhamento indisponível") from None
    return Response(status_code=204)


@router.delete("/{market}/{symbol}", status_code=204)
async def remove_entry(
    market: Market,
    symbol: Annotated[str, Path(pattern=SYMBOL_PATTERN, max_length=24)],
    user: CurrentUser,
    session: WatchlistSession,
) -> Response:
    table = watchlist_entries
    try:
        await session.execute(delete(table).where(
            table.c.user_id == user.id,
            table.c.market == market,
            table.c.symbol == symbol,
        ))
        await session.commit()
    except SQLAlchemyError:
        raise HTTPException(503, detail="Lista de acompanhamento indisponível") from None
    return Response(status_code=204)

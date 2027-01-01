"""Isolated SQLAlchemy engine and session helpers for the FinAnalytics V4 runtime (V4-01.2 P1).

Invariants:
- Explicitly requires `V4_DATABASE_URL` — NEVER falls back to legacy `DATABASE_URL`.
- Validates the target database with `assert_not_v3_database(..., allow_empty=False)` BEFORE
  yielding ANY sync or async session (protecting BOTH authentication and ledger routes!).
- Enforces SQLite `PRAGMA foreign_keys=ON` on every connection.
- Keys engine/session caches by normalized URL so configuration changes never reuse stale engines.
"""
from __future__ import annotations

import os
from typing import AsyncGenerator, Generator

from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, create_async_engine
from sqlalchemy.orm import Session, sessionmaker

from backend.domains.v4_ledger.schema import V4SchemaGuardError, assert_not_v3_database


class V4ConfigurationError(V4SchemaGuardError):
    """Raised when `V4_DATABASE_URL` is missing or invalid for the V4 runtime."""


def _resolve_v4_sync_url() -> str:
    raw = (os.environ.get("V4_DATABASE_URL") or "").strip()
    if not raw:
        raise V4ConfigurationError(
            "V4_DATABASE_URL_REQUIRED: V4_DATABASE_URL must be explicitly configured; legacy DATABASE_URL fallback is forbidden."
        )
    if raw.startswith("sqlite+aiosqlite:///"):
        return raw.replace("sqlite+aiosqlite:///", "sqlite:///", 1)
    return raw


def _resolve_v4_async_url() -> str:
    sync_url = _resolve_v4_sync_url()
    if sync_url.startswith("sqlite:///"):
        return sync_url.replace("sqlite:///", "sqlite+aiosqlite:///", 1)
    return sync_url


def create_v4_sync_engine(sync_url: str | None = None) -> Engine:
    url = sync_url or _resolve_v4_sync_url()
    connect_args = {"check_same_thread": False, "timeout": 15.0} if url.startswith("sqlite") else {}
    engine = create_engine(url, connect_args=connect_args, future=True)
    if engine.dialect.name == "sqlite":
        @event.listens_for(engine, "connect")
        def _set_fk(dbapi_connection, _record):
            cur = dbapi_connection.cursor()
            cur.execute("PRAGMA foreign_keys=ON")
            cur.close()
    return engine


def create_v4_async_engine(async_url: str | None = None) -> AsyncEngine:
    url = async_url or _resolve_v4_async_url()
    connect_args = {"timeout": 15.0} if "sqlite" in url else {}
    engine = create_async_engine(url, connect_args=connect_args, future=True)
    if engine.dialect.name == "sqlite":
        @event.listens_for(engine.sync_engine, "connect")
        def _set_fk(dbapi_connection, _record):
            cur = dbapi_connection.cursor()
            cur.execute("PRAGMA foreign_keys=ON")
            cur.close()
    return engine


_SYNC_FACTORIES: dict[str, tuple[Engine, sessionmaker]] = {}
_ASYNC_FACTORIES: dict[str, tuple[AsyncEngine, sessionmaker]] = {}


def _get_sync_engine_and_factory(sync_url: str) -> tuple[Engine, sessionmaker]:
    pair = _SYNC_FACTORIES.get(sync_url)
    if pair is None:
        eng = create_v4_sync_engine(sync_url)
        pair = (eng, sessionmaker(bind=eng, autoflush=False, autocommit=False))
        _SYNC_FACTORIES[sync_url] = pair
    return pair


def _get_async_engine_and_factory(async_url: str) -> tuple[AsyncEngine, sessionmaker]:
    pair = _ASYNC_FACTORIES.get(async_url)
    if pair is None:
        eng = create_v4_async_engine(async_url)
        pair = (eng, sessionmaker(eng, class_=AsyncSession, expire_on_commit=False))
        _ASYNC_FACTORIES[async_url] = pair
    return pair


def verify_configured_v4_database() -> str:
    """Validate that `V4_DATABASE_URL` is configured AND points to an authentic protected V4 schema."""
    sync_url = _resolve_v4_sync_url()
    eng, _ = _get_sync_engine_and_factory(sync_url)
    assert_not_v3_database(eng, allow_empty=False)
    return sync_url


def get_v4_sync_session() -> Generator[Session, None, None]:
    sync_url = verify_configured_v4_database()
    _, factory = _get_sync_engine_and_factory(sync_url)
    db = factory()
    try:
        yield db
    finally:
        db.close()


async def get_v4_async_session() -> AsyncGenerator[AsyncSession, None]:
    # Validate V4 database boundary BEFORE authentication or any async repository query!
    verify_configured_v4_database()
    async_url = _resolve_v4_async_url()
    _, factory = _get_async_engine_and_factory(async_url)
    async with factory() as session:
        yield session

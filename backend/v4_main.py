"""Dedicated isolated FastAPI runtime entrypoint for FinAnalytics V4 (ports 8101 / 3101).

Invariants (V4-01.2 P1):
- Mounts ONLY V4-compatible authentication and the neutral V4 financial core — ZERO legacy
  Pierre routers, ZERO `local_ledger_scope`, ZERO V3 `LegacyBase` imports.
- Requires explicit `V4_DATABASE_URL` and validates the V4 database boundary BEFORE
  authentication, authorization, or ledger queries (failing closed with HTTP 503).
- Configures explicit CORS origins strictly limited to the V4 development frontend (3101).
"""
from __future__ import annotations

import os
from typing import Sequence

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.exceptions import RequestValidationError
from fastapi.exception_handlers import request_validation_exception_handler
from fastapi.responses import JSONResponse

from backend.api.dependencies.database import get_db_session
from backend.api.routers.auth import router as auth_router
from backend.api.routers.v4_ledger import get_v4_db, router as v4_ledger_router
from backend.domains.v4_ledger.schema import V4SchemaGuardError
from backend.domains.v4_ledger.session import get_v4_async_session, get_v4_sync_session

DEFAULT_V4_CORS_ORIGINS: tuple[str, ...] = (
    "http://127.0.0.1:3101",
    "http://localhost:3101",
)


def _resolve_cors_origins(explicit: Sequence[str] | None = None) -> list[str]:
    if explicit is not None:
        origins = [o.strip() for o in explicit if o.strip() and o.strip() != "*"]
    else:
        raw = os.environ.get("V4_CORS_ORIGINS", "")
        origins = [o.strip() for o in raw.split(",") if o.strip() and o.strip() != "*"]
    return origins or list(DEFAULT_V4_CORS_ORIGINS)


def create_v4_app(*, allowed_origins: Sequence[str] | None = None) -> FastAPI:
    v4_app = FastAPI(title="FinAnalytics V4 Core", version="4.01.2")
    v4_app.add_middleware(
        CORSMiddleware,
        allow_origins=_resolve_cors_origins(allowed_origins),
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type"],
    )

    @v4_app.exception_handler(V4SchemaGuardError)
    async def _v4_schema_guard_handler(_request: Request, exc: V4SchemaGuardError) -> JSONResponse:
        return JSONResponse(
            status_code=503,
            content={"detail": {"code": "V4_DATABASE_BOUNDARY_REFUSED", "message": str(exc)}},
        )

    @v4_app.exception_handler(RequestValidationError)
    async def _v4_validation_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
        if request.url.path.rstrip("/").endswith(("/pluggy/credentials", "/auth/login")):
            return JSONResponse(
                status_code=422, content={"detail": {"code": "V4_PRIVATE_INPUT_INVALID"}},
                headers={"Cache-Control": "no-store"},
            )
        return await request_validation_exception_handler(request, exc)

    v4_app.dependency_overrides[get_db_session] = get_v4_async_session
    v4_app.dependency_overrides[get_v4_db] = get_v4_sync_session
    v4_app.include_router(auth_router, prefix="/api/v1")
    v4_app.include_router(v4_ledger_router, prefix="/api/v1")
    return v4_app


app = create_v4_app()

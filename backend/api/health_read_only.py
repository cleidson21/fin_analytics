"""Explicit local session app. It has no conventional login or financial writes."""
import asyncio
from contextlib import asynccontextmanager
import time

from fastapi import APIRouter, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.application.services.health_operational_session import HealthOperationalSession
from backend.core.config import settings


def create_health_session_app(*, operator_authorized: bool = False, minutes: int = 15):
    authorization = HealthOperationalSession.authorize(
        settings.DATABASE_URL, operator_authorized=operator_authorized, minutes=minutes)

    @asynccontextmanager
    async def lifespan(app):
        async def expire():
            await asyncio.sleep(max(0, authorization.monotonic_deadline - time.monotonic()))
            authorization.close()

        timer = asyncio.create_task(expire())
        try:
            yield
        finally:
            authorization.close()
            timer.cancel()
            try:
                await timer
            except asyncio.CancelledError:
                pass

    app = FastAPI(title='Health local read-only session', lifespan=lifespan,
                  docs_url=None, redoc_url=None, openapi_url=None)
    app.state.health_operational_session = authorization
    app.add_middleware(CORSMiddleware, allow_origins=[
        'http://127.0.0.1:3000', 'http://localhost:3000'],
        allow_methods=['GET', 'POST'], allow_headers=['Authorization', 'Content-Type'])
    from backend.api.routers.planning import router
    allowed = {'/planning/goals/budget-context', '/planning/goals/budget-context/session'}
    app.include_router(APIRouter(routes=[route for route in router.routes if route.path in allowed]),
                       prefix='/api/v1')
    return app

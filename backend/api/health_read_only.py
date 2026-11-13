"""Explicit local session app. It has no conventional login or financial writes."""
import asyncio
from contextlib import asynccontextmanager
import time

from fastapi import APIRouter, FastAPI, Request, Response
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
    local_origins = ['http://127.0.0.1:3000', 'http://localhost:3000']
    app.add_middleware(CORSMiddleware, allow_origins=local_origins,
        allow_methods=['HEAD', 'GET', 'POST'], allow_headers=['Authorization', 'Content-Type'],
        expose_headers=['X-Health-Session'])

    @app.middleware('http')
    async def session_availability(request, call_next):
        response = await call_next(request)
        response.headers['Cache-Control'] = 'no-store'
        return response

    @app.head('/api/v1/planning/goals/budget-context')
    async def window_status(request: Request):
        if (request.client is None or request.client.host not in {'127.0.0.1', '::1'}
                or (request.headers.get('origin') is not None
                    and request.headers['origin'] not in local_origins)):
            return Response(status_code=403)
        current = getattr(request.app.state, 'health_operational_session', None)
        if not isinstance(current, HealthOperationalSession):
            return Response(status_code=503)
        try:
            current.require_active()
        except RuntimeError:
            return Response(status_code=503)
        return Response(status_code=204, headers={'X-Health-Session': current.session_id})

    from backend.api.routers.planning import router
    allowed = {'/planning/goals/budget-context', '/planning/goals/budget-context/session'}
    app.include_router(APIRouter(routes=[route for route in router.routes if route.path in allowed]),
                       prefix='/api/v1')
    return app

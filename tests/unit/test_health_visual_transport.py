"""Dedicated browser transport over real routes and disposable certification only."""
from datetime import datetime, timedelta, timezone

from jose import jwt
import pytest

from test_goal_budget_certified_scope import certified_context, PATH
from test_health_operational_session import operational_context, login
from test_health_read_only import LOGIN, PASSWORD, files
from backend.core.config import settings


def test_token_deadline_is_bounded_by_the_dedicated_window(operational_context):
    fixture, app, client = operational_context
    before = files(fixture.path)
    deadline = datetime.now(timezone.utc) + timedelta(seconds=35)
    app.state.health_operational_session.expires_at = deadline
    response = client.post(LOGIN, json={'email': 'synthetic@example.test', 'password': PASSWORD})
    assert response.status_code == 200
    payload = response.json()
    claims = jwt.decode(payload['access_token'], settings.JWT_SECRET, algorithms=['HS256'])
    assert claims['exp'] <= int(deadline.timestamp())
    assert payload['refresh_token'] == ''
    assert files(fixture.path) == before
    assert fixture.calls == []


@pytest.mark.parametrize('origin,allowed', [
    ('http://127.0.0.1:3000', True), ('http://localhost:3000', True),
    ('http://127.0.0.1:3003', False), ('https://untrusted.example', False),
    ('http://127.0.0.1:3000.evil.example', False),
])
def test_exact_origin_allowlist(operational_context, origin, allowed):
    fixture, app, client = operational_context
    response = client.options(LOGIN, headers={'Origin': origin,
        'Access-Control-Request-Method': 'POST',
        'Access-Control-Request-Headers': 'content-type'})
    assert response.status_code == (200 if allowed else 400)
    assert response.headers.get('access-control-allow-origin') == (origin if allowed else None)
    assert 'access-control-allow-credentials' not in response.headers
    assert fixture.calls == []


def test_probe_never_reads_sources_and_routes_methods_remain_closed(operational_context):
    fixture, app, client = operational_context
    probe = client.head(PATH, headers={'Origin': 'http://127.0.0.1:3000'})
    assert probe.status_code == 204
    assert probe.headers['X-Health-Session'] == app.state.health_operational_session.session_id
    assert probe.headers['Cache-Control'] == 'no-store'
    assert probe.headers['Access-Control-Expose-Headers'] == 'X-Health-Session'
    assert client.put(LOGIN).status_code == 405
    assert client.delete(PATH).status_code == 405
    assert client.post('/api/v1/auth/login', json={}).status_code == 404
    assert client.get('/api/v1/accounts').status_code == 404
    assert client.get('/proxy?url=http://example.test').status_code == 404
    assert fixture.calls == []


def test_head_is_separate_and_never_opens_sqlite_sources_certificates_or_jwt(operational_context, monkeypatch):
    fixture, app, client = operational_context
    from backend.application.services import health_operational_session, local_ledger_scope
    from backend.database import health_read_only
    from backend.infrastructure.security.jwt_service import JWTService
    import sqlite3
    import aiosqlite
    def forbidden(*args, **kwargs):
        pytest.fail('HEAD attempted protected I/O or token issuance')
    monkeypatch.setattr(sqlite3, 'connect', forbidden)
    monkeypatch.setattr(aiosqlite, 'connect', forbidden)
    monkeypatch.setattr(health_operational_session, 'create_engine', forbidden)
    monkeypatch.setattr(health_operational_session, 'read_certificate', forbidden)
    monkeypatch.setattr(local_ledger_scope, 'read_certificate', forbidden)
    monkeypatch.setattr(health_operational_session.HealthOperationalSession, 'validate', forbidden)
    monkeypatch.setattr(health_read_only, 'health_read_only_session', forbidden)
    monkeypatch.setattr(JWTService, 'create_access_token', forbidden)
    permit = app.state.health_operational_session
    before = (permit.expires_at, permit.monotonic_deadline, permit.session_id)
    from backend.api.routers.planning import router
    head_route = next(route for route in app.routes if 'HEAD' in getattr(route, 'methods', set()))
    get_route = next(route for route in router.routes
                     if route.path == '/planning/goals/budget-context' and 'GET' in route.methods)
    assert head_route.endpoint is not get_route.endpoint
    for _ in range(3):
        response = client.head(PATH)
        assert response.status_code == 204
        assert response.content == b''
        assert response.headers['X-Health-Session'] == permit.session_id
        assert 'set-cookie' not in response.headers
    assert before == (permit.expires_at, permit.monotonic_deadline, permit.session_id)
    assert fixture.calls == []


@pytest.mark.parametrize('condition', ['closed', 'flag', 'expired', 'monotonic', 'missing-session',
    'ledger', 'production', 'issuance', 'runtime'])
def test_head_denies_inactive_windows_without_financial_access(operational_context, monkeypatch, condition):
    fixture, app, client = operational_context
    import time
    permit = app.state.health_operational_session
    if condition == 'closed':
        permit.close()
    elif condition == 'flag':
        monkeypatch.setattr(settings, 'PLANNING_HEALTH_READ_ONLY_ENABLED', False)
    elif condition == 'expired':
        permit.expires_at = datetime.now(timezone.utc) - timedelta(seconds=1)
    elif condition == 'monotonic':
        permit.monotonic_deadline = time.monotonic() - 1
    elif condition in {'ledger', 'production', 'issuance'}:
        name, value = {'ledger': ('LOCAL_LEDGER_ENABLED', False),
            'production': ('ENVIRONMENT', 'production'),
            'issuance': ('LOCAL_LEDGER_HEALTH_ISSUANCE_ENABLED', True)}[condition]
        monkeypatch.setattr(settings, name, value)
    elif condition == 'runtime':
        import sqlite3
        monkeypatch.setattr(sqlite3, 'sqlite_version', '3.50.4')
    else:
        app.state.health_operational_session = None
    response = client.head(PATH)
    assert response.status_code == 503
    assert response.content == b''
    assert 'X-Health-Session' not in response.headers
    assert response.headers['Cache-Control'] == 'no-store'
    assert fixture.calls == []


@pytest.mark.parametrize('origin,status', [('http://127.0.0.1:3000', 204),
    ('http://localhost:3000', 204), ('https://untrusted.example', 403), ('null', 403)])
def test_head_checks_origin_and_cors_without_a_token(operational_context, origin, status):
    fixture, app, client = operational_context
    response = client.head(PATH, headers={'Origin': origin})
    assert response.status_code == status
    assert response.headers.get('Access-Control-Allow-Origin') == (origin if status == 204 else None)
    assert response.content == b''
    assert fixture.calls == []


def test_head_preflight_allows_only_local_origins(operational_context):
    fixture, app, client = operational_context
    for origin, status in [('http://127.0.0.1:3000', 200), ('https://untrusted.example', 400)]:
        response = client.options(PATH, headers={'Origin': origin, 'Access-Control-Request-Method': 'HEAD'})
        assert response.status_code == status
    assert fixture.calls == []


def test_head_rejects_a_non_loopback_client(operational_context):
    fixture, app, client = operational_context
    from fastapi.testclient import TestClient
    with TestClient(app, client=('192.0.2.15', 55001)) as remote:
        assert remote.head(PATH).status_code == 403
    assert fixture.calls == []


def test_backend_counts_all_gets_including_refusals(operational_context):
    fixture, app, client = operational_context
    counts = {'GET': 0, 'HEAD': 0, 'POST': 0}
    original = app.middleware_stack
    async def count_received(scope, receive, send):
        if scope['type'] == 'http' and scope['path'] in {PATH.split('?')[0], LOGIN}:
            counts[scope['method']] = counts.get(scope['method'], 0) + 1
        await original(scope, receive, send)
    app.middleware_stack = count_received
    try:
        for _ in range(3):
            assert client.head(PATH).status_code == 204
        assert counts['GET'] == 0
        headers = login(client)
        assert counts['GET'] == 0 and counts['POST'] == 1 and fixture.calls == []
        assert client.get(PATH, headers=headers).status_code == 200
        assert counts['GET'] == 1
        for _ in range(3):
            assert client.head(PATH).status_code == 204
        fixture.calls.clear()
        assert client.get(PATH).status_code == 401
        assert counts['GET'] == 2 and fixture.calls == []
        app.state.health_operational_session.close()
        assert client.head(PATH).status_code == 503
        assert counts['GET'] == 2
        # An explicit refused GET still consumes a request, before any source.
        fixture.calls.clear()
        assert client.get(PATH).status_code == 503
        assert counts['GET'] == 3 and fixture.calls == []
    finally:
        app.middleware_stack = original


def test_conventional_token_cannot_replace_session_bound_health_token(operational_context):
    fixture, app, client = operational_context
    assert client.get(PATH, headers=fixture.headers).status_code == 403
    assert fixture.calls == []
    headers = login(client)
    assert client.get(PATH, headers=headers).status_code == 200
    app.state.health_operational_session.close()
    fixture.calls.clear()
    assert client.get(PATH, headers=headers).status_code == 503
    assert fixture.calls == []

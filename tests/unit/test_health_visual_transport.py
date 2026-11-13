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
    probe = client.get(PATH, headers={'Origin': 'http://127.0.0.1:3000'})
    assert probe.status_code == 401
    assert probe.headers['X-Health-Session'] == app.state.health_operational_session.session_id
    assert probe.headers['Cache-Control'] == 'no-store'
    assert probe.headers['Access-Control-Expose-Headers'] == 'X-Health-Session'
    assert client.put(LOGIN).status_code == 405
    assert client.delete(PATH).status_code == 405
    assert client.post('/api/v1/auth/login', json={}).status_code == 404
    assert client.get('/api/v1/accounts').status_code == 404
    assert client.get('/proxy?url=http://example.test').status_code == 404
    assert fixture.calls == []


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

"""Synthetic source selection and child-process isolation, never real secrets."""
import json
import os
import subprocess
import sys
from datetime import datetime, timedelta, timezone

import httpx
import pytest

from backend.application.ai_runtime.errors import AIContractError
from backend.integrations.ai import gemini_lab_credentials as credentials
from backend.integrations.ai.gemini_provider import GeminiAIProvider


@pytest.fixture
def dotenv(tmp_path, monkeypatch):
    path = tmp_path / '.env'
    path.write_text('GEMINI_API_KEY=synthetic-root-key\n', encoding='utf-8')
    monkeypatch.setattr(credentials, '_ROOT_DOTENV', path)
    monkeypatch.setenv('GEMINI_API_KEY', 'synthetic-other-project-key')
    monkeypatch.setenv('GOOGLE_API_KEY', 'synthetic-google-other-key')
    return path


@pytest.mark.asyncio
async def test_root_source_is_explicit_and_sdk_alternatives_cannot_override(dotenv, monkeypatch):
    monkeypatch.setenv('GOOGLE_GENAI_USE_VERTEXAI', 'true')
    monkeypatch.setenv('GOOGLE_GENAI_USE_ENTERPRISE', 'true')
    monkeypatch.setenv('GOOGLE_CLOUD_PROJECT', 'synthetic-other-project')
    monkeypatch.setenv('GOOGLE_APPLICATION_CREDENTIALS', 'synthetic-nonexistent-adc.json')
    monkeypatch.setenv('GOOGLE_GEMINI_BASE_URL', 'https://untrusted.example')
    selected = credentials.load_root_gemini_lab_credential()
    selected.require_current_source()
    assert selected.api_key == 'synthetic-root-key'
    assert selected.api_key not in repr(selected)
    assert selected.source == 'ROOT_DOTENV_GEMINI_API_KEY'
    provider = GeminiAIProvider(api_key=selected.api_key, transport=httpx.MockTransport(lambda _: None))
    try:
        api = provider._client._api_client
        assert api.api_key == selected.api_key and api.vertexai is False
        assert str(api._http_options.base_url).rstrip('/') == 'https://generativelanguage.googleapis.com'
        assert os.environ['GEMINI_API_KEY'] == 'synthetic-other-project-key'
    finally:
        await provider.aclose()


@pytest.mark.parametrize('content', ['', 'GEMINI_API_KEY=\n',
    'GEMINI_API_KEY=first\nGEMINI_API_KEY=second\n',
    'GEMINI_API_KEY=${GOOGLE_API_KEY}\n',
    'GEMINI_API_KEY=first\ngemini_api_key=second\n'])
def test_absent_or_ambiguous_root_key_never_falls_back(dotenv, content):
    dotenv.write_text(content, encoding='utf-8')
    with pytest.raises(AIContractError):
        credentials.load_root_gemini_lab_credential()


def test_changed_source_is_refused(dotenv):
    selected = credentials.load_root_gemini_lab_credential()
    dotenv.write_text('GEMINI_API_KEY=synthetic-changed-key\n', encoding='utf-8')
    with pytest.raises(AIContractError):
        selected.require_current_source()


def test_missing_file_never_uses_ambient_key(dotenv):
    dotenv.unlink()
    with pytest.raises(AIContractError):
        credentials.load_root_gemini_lab_credential()


def test_configured_lab_factory_uses_root_key_and_rechecks_source(dotenv, monkeypatch):
    from backend.integrations.ai import planning_gemini_lab as laboratory

    config = dotenv.parent / 'lab-private.json'
    config.write_text(json.dumps({
        'project': 'Default Gemini Project', 'model_id': laboratory.MODEL,
        'key_match_confirmed': True, 'free_tier_confirmed': True,
        'billing_unchanged_confirmed': True, 'free_model_eligible': True,
        'expires_at': (datetime.now(timezone.utc) + timedelta(minutes=10)).isoformat(),
        'allowed_user_ids': ['synthetic-laboratory-user'],
    }), encoding='utf-8')
    calls = []

    def provider_factory(**kwargs):
        calls.append(kwargs['api_key'])
        return object()

    monkeypatch.setattr(laboratory, 'GeminiAIProvider', provider_factory)
    lab = laboratory.configured_lab(config)
    lab.provider_factory()
    assert calls == ['synthetic-root-key']
    assert os.environ['GEMINI_API_KEY'] == 'synthetic-other-project-key'
    dotenv.write_text('GEMINI_API_KEY=synthetic-replaced-key\n', encoding='utf-8')
    with pytest.raises(AIContractError):
        lab.provider_factory()
    assert len(calls) == 1


@pytest.mark.asyncio
async def test_catalog_uses_root_source_and_refuses_another_file(dotenv, monkeypatch):
    from backend.integrations.ai import gemini_synthetic_demo as demo

    calls = []

    class CatalogProvider:
        catalog_metadata = ()

        def __init__(self, *, api_key, **kwargs):
            calls.append(api_key)

        async def discover_models(self):
            return ()

        async def aclose(self):
            pass

    monkeypatch.setattr(demo, 'GeminiAIProvider', CatalogProvider)
    report = await demo.catalog_report()
    assert report['catalog_status'] == 'COMPLETED'
    assert calls == ['synthetic-root-key']
    denied = await demo.catalog_report(dotenv_path=dotenv.parent / 'other.env')
    assert denied['catalog_status'] == 'BLOCKED_CREDENTIAL_ABSENT'
    assert len(calls) == 1


def test_child_environment_does_not_change_parent(dotenv):
    original = dict(os.environ)
    child = credentials.gemini_lab_child_environment()
    assert not any(name.upper().startswith(('GOOGLE_', 'GEMINI_')) for name in child)
    report = subprocess.run([sys.executable, '-B', '-c',
        "import os,json; print(json.dumps({'isolated': not any(k.upper().startswith(('GOOGLE_','GEMINI_')) for k in os.environ)}))"],
        env=child, check=True, capture_output=True, text=True)
    assert json.loads(report.stdout)['isolated'] is True
    assert dict(os.environ) == original

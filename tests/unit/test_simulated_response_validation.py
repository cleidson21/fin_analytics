"""R4-G.2: closed response variants against the unchanged R6.4 oracle."""
import socket
import sqlite3
import json
from copy import deepcopy
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.api.dependencies.auth import get_current_user
from backend.api.routers.planning import router
from backend.core.config import settings
from backend.integrations.ai.audit_demo import synthetic_scenario
from backend.application.services.simulated_planning_comparison import (
    ADAPTERS, SCENARIOS, FIXTURE_ID, UnknownScenario,
    certified_fixture, compare_fixture, simulated_adapter,
)
from backend.application.services.simulated_response_validation import diagnose


CASES = [
    ('FINANCIAL_MISMATCH', 1, 'REJECTED', 'FACTUAL', 'FACT_MISMATCH', 'facts.required_monthly_contribution', '100.00', '120.00'),
    ('MISSING_FIELD', 0, 'REJECTED', 'STRUCTURAL', 'MISSING_REQUIRED_FIELD', 'facts.target_amount', None, None),
    ('INVALID_TYPE', 1, 'REJECTED', 'STRUCTURAL', 'INVALID_TYPE_FORMAT', 'facts.required_monthly_contribution', 'canonical decimal string', 'int'),
    ('UNSUPPORTED_CLAIM', 1, 'UNSUPPORTED', 'UNSUPPORTED', 'CLAIM_UNSUPPORTED', 'claims[0].future_return', None, '0.08'),
    ('CONTRADICTORY_CLAIM', 1, 'REJECTED', 'FACTUAL', 'CLAIM_CONTRADICTION', 'claims[0].target_amount', '1200.00', '900.00'),
    ('SEMANTIC_CHANGE', 1, 'REJECTED', 'FACTUAL', 'CLAIM_CONTRADICTION', 'claims[0].required_monthly_contribution', '100.00', '0.00'),
]


def test_frontend_contract_snapshots_match_real_service():
    directory = Path(__file__).resolve().parents[2] / 'frontend/src/app/wealth-intelligence/planning/components'
    assert json.loads((directory/'comparisonFixture.json').read_text(encoding='utf8')) == compare_fixture()
    snapshots = json.loads((directory/'comparisonDiagnosticsFixture.json').read_text(encoding='utf8'))
    assert snapshots == {scenario: compare_fixture(scenario=scenario) for scenario in SCENARIOS if scenario != 'VALID'}


@pytest.mark.parametrize('scenario,index,status,category,code,field,expected,found', CASES)
def test_closed_variants_are_independent_deterministic_and_have_no_io(
    monkeypatch, scenario, index, status, category, code, field, expected, found,
):
    def denied(*args, **kwargs):
        raise AssertionError('R4-G.2 cannot use network or SQLite')
    monkeypatch.setattr(socket.socket, 'connect', denied)
    monkeypatch.setattr(sqlite3, 'connect', denied)
    oracle = certified_fixture()
    snapshot = deepcopy(oracle)
    first = compare_fixture(scenario=scenario)
    assert first == compare_fixture(scenario=scenario)
    row = first['results'][index]
    assert row['validation']['status'] == status
    diagnostic, = row['validation']['diagnostics']
    assert (diagnostic['failure_class'], diagnostic['code'], diagnostic['field'], diagnostic['expected'], diagnostic['found']) == (category, code, field, expected, found)
    assert diagnostic['evidence_reference'] == FIXTURE_ID
    assert diagnostic['contract_error'] == (None if category == 'UNSUPPORTED' else 'OUTPUT_SCHEMA_INVALID' if category == 'STRUCTURAL' else 'OUTPUT_SOURCE_INVALID')
    assert row['facts'] == {} and row['explanation'] is None
    other = first['results'][1-index]
    assert other['validation'] == dict(status='VALIDATED', diagnostics=[], scenario_id=scenario)
    assert other['facts'] == dict(oracle.facts)
    assert certified_fixture() is oracle and oracle == snapshot
    assert all(d['kind'] != 'FIXED_EDITORIAL_SIMULATION' for d in first['differences'])
    assert not {'winner', 'score', 'ranking', 'latency', 'tokens', 'cost'} & first.keys()
    # A caller cannot mutate the oracle or later diagnostics through this result.
    diagnostic['expected'] = 'tampered'
    assert compare_fixture(scenario=scenario)['results'][index]['validation']['diagnostics'][0]['expected'] == expected


def check(response, allowed=None):
    original = simulated_adapter(ADAPTERS[0], certified_fixture())
    return diagnose(response, adapter=ADAPTERS[0], fixture=certified_fixture(),
                    allowed_explanation=original['explanation'] if allowed is None else allowed)


def test_valid_g1_financial_and_editorial_contract_is_preserved():
    result = compare_fixture()
    assert result['response_scenario_id'] == 'VALID'
    assert result['available_scenarios'] == list(SCENARIOS)
    assert all(r['validation']['status'] == 'VALIDATED' for r in result['results'])
    assert result['results'][0]['facts'] == result['results'][1]['facts']
    assert result['differences'][0]['kind'] == 'FIXED_EDITORIAL_SIMULATION'


@pytest.mark.parametrize('value', [100, 100.0, None, True, '100', '100.0', 'NaN', '1e2', 'R$ 100,00'])
def test_no_financial_type_or_format_coercion(value):
    response = simulated_adapter(ADAPTERS[0], certified_fixture())
    response['facts']['required_monthly_contribution'] = value
    assert check(response)[0]['failure_class'] == 'STRUCTURAL'


def test_unknown_prose_is_unsupported_not_declared_false():
    response = simulated_adapter(ADAPTERS[0], certified_fixture())
    response['explanation'] = 'Esta frase não pode ser verificada pela fixture.'
    assert [(d['failure_class'], d['code']) for d in check(response)] == [('UNSUPPORTED', 'EXPLANATION_UNSUPPORTED')]


def test_semantic_contradiction_is_structured_not_literal_matching():
    response = simulated_adapter(ADAPTERS[0], certified_fixture())
    response['claims'] = [dict(field='required_monthly_contribution', relation='NOT_REQUIRED', value='0.00')]
    # Even matching editorial text cannot make a contradictory claim valid.
    assert check(response)[0]['code'] == 'CLAIM_CONTRADICTION'


@pytest.mark.parametrize('mutation,code', [
    (lambda r: r.update(source='invented-source'), 'SOURCE_MISMATCH'),
    (lambda r: r['facts'].update(as_of_date='2026-10-28'), 'FACT_MISMATCH'),
    (lambda r: r['facts'].update(horizon_months='13'), 'FACT_MISMATCH'),
    (lambda r: r.update(claims=[{'field': 'target_amount'}]), 'INVALID_TYPE_FORMAT'),
    (lambda r: r.update(claims=[dict(field='target_amount', relation='MAYBE', value='1200.00')]), 'CLAIM_UNSUPPORTED'),
])
def test_sources_periods_and_claim_schema(mutation, code):
    response = simulated_adapter(ADAPTERS[0], certified_fixture())
    mutation(response)
    assert check(response)[0]['code'] == code


def test_both_adapters_are_validated_independently(monkeypatch):
    from backend.application.services import simulated_planning_comparison as service
    original = service.simulated_adapter
    def invalid(adapter, fixture):
        row = original(adapter, fixture)
        row['facts']['target_amount'] = '1.00' if adapter == ADAPTERS[0] else '2.00'
        return row
    monkeypatch.setattr(service, 'simulated_adapter', invalid)
    rows = service.compare_fixture()['results']
    assert [r['validation']['diagnostics'][0]['found'] for r in rows] == ['1.00', '2.00']
    assert all(r['validation']['status'] == 'REJECTED' for r in rows)
    assert rows and service.compare_fixture()['differences'][0]['kind'] != 'FIXED_EDITORIAL_SIMULATION'


@pytest.mark.parametrize('malformed', [False, True])
def test_adapter_cannot_self_certify_open_prose_or_malformed_response(monkeypatch, malformed):
    from backend.application.services import simulated_planning_comparison as service
    original = service.simulated_adapter
    def changed(adapter, fixture):
        if malformed:
            return None
        row = original(adapter, fixture)
        row['explanation'] = 'A meta é R$ 999,00.'
        return row
    monkeypatch.setattr(service, 'simulated_adapter', changed)
    for row in service.compare_fixture()['results']:
        assert row['validation']['status'] == ('REJECTED' if malformed else 'UNSUPPORTED')
        assert row['explanation'] is None and row['facts'] == {}


def test_http_closed_scenarios_authentication_and_development_only(monkeypatch):
    app = FastAPI()
    app.include_router(router, prefix='/api/v1')
    client = TestClient(app)
    path = '/api/v1/planning/ai-lab/comparison'
    assert client.get(path+'?scenario=FINANCIAL_MISMATCH').status_code == 401
    app.dependency_overrides[get_current_user] = lambda: synthetic_scenario().principal
    monkeypatch.setattr(settings, 'ENVIRONMENT', 'development')
    monkeypatch.setattr(settings, 'PLANNING_COMPARISON_DEMO_ENABLED', False)
    assert client.get(path+'?scenario=FINANCIAL_MISMATCH').status_code == 503
    monkeypatch.setattr(settings, 'PLANNING_COMPARISON_DEMO_ENABLED', True)
    monkeypatch.setattr(settings, 'ENVIRONMENT', 'production')
    assert client.get(path+'?scenario=FINANCIAL_MISMATCH').status_code == 503
    monkeypatch.setattr(settings, 'ENVIRONMENT', 'development')
    for scenario in SCENARIOS:
        assert client.get(path+'?scenario='+scenario).json() == compare_fixture(scenario=scenario)
    for query in ('scenario=LIVE', 'scenario=', 'scenario=VALID&scenario=INVALID_TYPE', 'scenario=VALID&prompt=x', 'model=gemini'):
        assert client.get(path+'?'+query).status_code == 422
    with pytest.raises(UnknownScenario):
        compare_fixture(scenario='LIVE')

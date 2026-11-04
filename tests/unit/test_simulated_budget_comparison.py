"""R4-G.3 reuses the real R6.5 budget oracle; no provider/DB access."""
from copy import deepcopy
from dataclasses import replace
from decimal import Decimal
import json
from pathlib import Path
import socket
import sqlite3

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from backend.api.dependencies.auth import get_current_user
from backend.api.routers.planning import router
from backend.core.config import settings
from backend.integrations.ai.audit_demo import synthetic_scenario
from backend.application.services import simulated_planning_comparison as service
from backend.application.services.simulated_response_validation import diagnose


def test_r65_uses_certified_service_exact_oracle_and_no_inverse_or_io(monkeypatch):
    from backend.domains.planning.goal_budget import GoalBudgetPreviewService
    from backend.domains.planning.required_contribution_solver import RequiredContributionSolver
    original = GoalBudgetPreviewService.preview
    calls = []
    def observed(self, *args):
        result = original(self, *args)
        calls.append(result)
        return result
    def denied(*args, **kwargs):
        raise AssertionError('No inverse solve, provider, network or financial storage')
    service.certified_budget_fixture.cache_clear()
    monkeypatch.setattr(GoalBudgetPreviewService, 'preview', observed)
    monkeypatch.setattr(RequiredContributionSolver, 'solve', denied)
    monkeypatch.setattr(socket.socket, 'connect', denied)
    monkeypatch.setattr(sqlite3, 'connect', denied)
    first = service.compare_fixture(service.BUDGET_FIXTURE_ID)
    assert len(calls) == 1 and len(calls[0].items) == 2
    facts = first['results'][0]['facts']
    for summary in calls[0].request.summaries:
        key = summary.scenario_id.lower()
        assert (summary.allocated_total, summary.unallocated_amount, summary.exceeded_amount) == (Decimal('300'), Decimal('0'), Decimal('50'))
        assert facts[key+'_allocated_total'] == format(summary.allocated_total, '.2f')
        assert facts[key+'_exceeded_amount'] == format(summary.exceeded_amount, '.2f')
    assert first['fixture_id'] == service.BUDGET_FIXTURE_ID and first['fixture_version'] == '1'
    assert first['fixture_contract'] == 'R6.5'
    assert first['source_contract'] == 'GOAL_BUDGET_PREVIEW_CONTRACT.md'
    assert 'test_budget_independent_exact_oracles' in first['oracle_evidence']
    assert first['certified_inputs']['allocations']['A'] == first['certified_inputs']['allocations']['B']
    assert facts['budget_origin'] == 'ASSUMPTION' and 'required_monthly_contribution' not in facts
    assert first == service.compare_fixture(service.BUDGET_FIXTURE_ID)
    assert len(calls) == 1


def test_both_adapters_receive_the_same_frozen_r65_input_and_do_not_contaminate_r64(monkeypatch):
    before = service.compare_fixture()
    original = service.simulated_adapter
    seen = []
    def observed(adapter, fixture):
        seen.append(fixture)
        return original(adapter, fixture)
    monkeypatch.setattr(service, 'simulated_adapter', observed)
    result = service.compare_fixture(service.BUDGET_FIXTURE_ID)
    assert seen[0] is seen[1] is service.certified_budget_fixture()
    assert result['results'][0]['facts'] == result['results'][1]['facts']
    assert all(row['validation']['status'] == 'VALIDATED' for row in result['results'])
    result['results'][0]['facts']['monthly_budget'] = 'tampered'
    result['certified_inputs']['allocations']['A'][0]['contribution'] = 'tampered'
    assert service.compare_fixture() == before
    assert service.compare_fixture(service.BUDGET_FIXTURE_ID)['results'][0]['facts']['monthly_budget'] == '250.00'
    forged = replace(service.certified_budget_fixture(), version='forged')
    with pytest.raises(service.FixtureUnavailable):
        original(service.ADAPTERS[0], forged)


@pytest.mark.parametrize('scenario,status,code', [
    ('VALID','VALIDATED',None),
    ('FINANCIAL_MISMATCH','REJECTED','FACT_MISMATCH'),
    ('MISSING_FIELD','REJECTED','MISSING_REQUIRED_FIELD'),
    ('INVALID_TYPE','REJECTED','INVALID_TYPE_FORMAT'),
    ('UNSUPPORTED_CLAIM','UNSUPPORTED','CLAIM_UNSUPPORTED'),
    ('CONTRADICTORY_CLAIM','REJECTED','CLAIM_CONTRADICTION'),
    ('SEMANTIC_CHANGE','REJECTED','CLAIM_CONTRADICTION'),
    ('UNEQUAL_TOTALS','REJECTED','CONTRACT_INVARIANT_VIOLATION'),
])
def test_r65_closed_scenarios_diagnostics_and_safety(monkeypatch, scenario, status, code):
    def denied(*args, **kwargs):raise AssertionError('No external or SQLite IO')
    monkeypatch.setattr(socket.socket,'connect',denied)
    monkeypatch.setattr(sqlite3,'connect',denied)
    result = service.compare_fixture(service.BUDGET_FIXTURE_ID, scenario=scenario)
    assert result == service.compare_fixture(service.BUDGET_FIXTURE_ID, scenario=scenario)
    assert not {'ranking','winner','tokens','cost','latency'} & result.keys()
    index = 0 if scenario == 'MISSING_FIELD' else 1
    row = result['results'][index]
    assert row['validation']['status'] == status
    assert result['results'][1-index]['validation']['status'] == 'VALIDATED'
    assert all(r['real_inference'] is False and r['source'] == service.BUDGET_FIXTURE_ID for r in result['results'])
    if code:
        assert code in [d['code'] for d in row['validation']['diagnostics']]
        assert row['facts'] == {} and row['explanation'] is None
        assert all(d['evidence_reference'] == service.BUDGET_FIXTURE_ID for d in row['validation']['diagnostics'])
        assert result['differences'][0]['kind'] != 'FIXED_EDITORIAL_SIMULATION'


@pytest.mark.parametrize('field,value', [
    ('b_allocated_total','301.00'), ('a_allocated_total','301.00'),
    ('a_exceeded_amount','0.00'), ('return_type','REAL'), ('output_mode','REAL'),
    ('target_value_basis','REAL'), ('budget_origin','BANK_BALANCE'),
])
def test_contract_specific_invariants(field, value):
    fixture = service.certified_budget_fixture()
    row = service.simulated_adapter(service.ADAPTERS[0], fixture)
    row['facts'][field] = value
    diagnostics = diagnose(row, adapter=service.ADAPTERS[0], fixture=fixture, allowed_explanation=fixture.explanations[0])
    assert diagnostics[0]['failure_class'] == 'FACTUAL'
    assert diagnostics[0]['expected'] == dict(fixture.facts)[field]
    if field.endswith('allocated_total'):
        invariant = next(d for d in diagnostics if d['code']=='CONTRACT_INVARIANT_VIOLATION')
        assert value in invariant['found'] and invariant['expected'] == '300.00 = 300.00'


def test_r64_rules_do_not_become_r65_claims_or_scenarios():
    fixture = service.certified_budget_fixture()
    row = service.simulated_adapter(service.ADAPTERS[0], fixture)
    row['claims'] = [dict(field='required_monthly_contribution', relation='NOT_REQUIRED', value='0.00')]
    assert diagnose(row, adapter=service.ADAPTERS[0], fixture=fixture, allowed_explanation=fixture.explanations[0])[0]['failure_class'] == 'UNSUPPORTED'
    with pytest.raises(service.UnknownScenario):
        service.compare_fixture(scenario='UNEQUAL_TOTALS')


def test_budget_excess_does_not_certify_affordability():
    fixture = service.certified_budget_fixture()
    row = service.simulated_adapter(service.ADAPTERS[0], fixture)
    row['claims'] = [dict(field='affordability', relation='EQUAL', value='sustainable')]
    row['explanation'] = 'O orçamento é sustentável.'
    reasons = diagnose(row, adapter=service.ADAPTERS[0], fixture=fixture, allowed_explanation=fixture.explanations[0])
    assert [(d['failure_class'], d['code']) for d in reasons] == [('UNSUPPORTED','CLAIM_UNSUPPORTED')]


def test_comparison_flag_remains_default_off():
    assert type(settings).model_fields['PLANNING_COMPARISON_DEMO_ENABLED'].default is False


def test_corrupt_r65_oracle_fails_closed(monkeypatch):
    from backend.domains.planning.goal_budget import GoalBudgetPreviewService
    original = GoalBudgetPreviewService.preview
    def wrong(self,*args):
        result = original(self,*args)
        request = deepcopy(result.request)
        object.__setattr__(request,'summaries',tuple(replace(s,exceeded_amount=Decimal('0')) for s in request.summaries))
        return replace(result,request=request)
    service.certified_budget_fixture.cache_clear()
    monkeypatch.setattr(GoalBudgetPreviewService,'preview',wrong)
    try:
        with pytest.raises(service.FixtureUnavailable):service.certified_budget_fixture()
    finally:service.certified_budget_fixture.cache_clear()


def test_r65_frontend_contract_snapshot_matches_real_service():
    path = Path(__file__).resolve().parents[2]/'frontend/src/app/wealth-intelligence/planning/components/budgetComparisonFixture.json'
    assert json.loads(path.read_text(encoding='utf8')) == {s:service.compare_fixture(service.BUDGET_FIXTURE_ID,scenario=s) for s in service.certified_budget_fixture().scenarios}


def test_http_closed_fixture_selection_and_gates(monkeypatch):
    app=FastAPI();app.include_router(router,prefix='/api/v1')
    client=TestClient(app);path='/api/v1/planning/ai-lab/comparison'
    query='?fixture='+service.BUDGET_FIXTURE_ID
    assert client.get(path+query).status_code==401
    app.dependency_overrides[get_current_user]=lambda:synthetic_scenario().principal
    monkeypatch.setattr(settings,'ENVIRONMENT','development')
    monkeypatch.setattr(settings,'PLANNING_COMPARISON_DEMO_ENABLED',False)
    assert client.get(path+query).status_code==503
    monkeypatch.setattr(settings,'PLANNING_COMPARISON_DEMO_ENABLED',True)
    monkeypatch.setattr(settings,'ENVIRONMENT','production')
    assert client.get(path+query).status_code==503
    monkeypatch.setattr(settings,'ENVIRONMENT','development')
    for reference in service.FIXTURE_IDS:
        for scenario in service.resolve_fixture(reference).scenarios:
            response=client.get(path,params={'fixture':reference,'scenario':scenario})
            assert response.status_code==200 and response.json()==service.compare_fixture(reference,scenario=scenario)
    for suffix in ('?fixture=unknown','?fixture=../../x','?fixture=','?fixture=x&fixture=y','?fixture_id='+service.BUDGET_FIXTURE_ID,'?scenario=UNEQUAL_TOTALS','?model=LIVE'):
        assert client.get(path+suffix).status_code==422

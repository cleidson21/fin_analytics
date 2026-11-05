"""Single Goal: resolving target absence reveals pre-existing current absence."""
from copy import deepcopy
from dataclasses import replace, FrozenInstanceError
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

ID=service.BLOCKER_FIXTURE_ID


def test_same_goal_priority_transition_is_returned_by_service(monkeypatch):
    from backend.domains.planning.goal_budget import GoalBudgetPreviewService
    from backend.domains.planning.scenario_comparison import ScenarioComparisonEngine
    from backend.domains.planning.required_contribution_solver import RequiredContributionSolver
    service.unavailable_goal_fixture()
    preview=GoalBudgetPreviewService.preview;compare=ScenarioComparisonEngine.compare
    produced=[];calls=[];inputs=[]
    def observe(self,*args):
        result=preview(self,*args);produced.append(result);return result
    def observed_compare(self,*a,**kw):calls.append(kw);return compare(self,*a,**kw)
    def deny(*a,**kw):raise AssertionError('No IO, permits, inference or inverse solve')
    service.blocker_transition_fixture.cache_clear()
    monkeypatch.setattr(GoalBudgetPreviewService,'preview',observe)
    monkeypatch.setattr(ScenarioComparisonEngine,'compare',observed_compare)
    monkeypatch.setattr(RequiredContributionSolver,'solve',deny)
    monkeypatch.setattr(socket.socket,'connect',deny);monkeypatch.setattr(sqlite3,'connect',deny)
    adapter=service.simulated_adapter
    def track(name,fixture):inputs.append(fixture);return adapter(name,fixture)
    monkeypatch.setattr(service,'simulated_adapter',track)
    response=service.compare_fixture(ID)
    assert response==service.compare_fixture(ID)
    assert len(produced)==len(calls)==2  # Only the other, calculable Goal reaches the Engine.
    assert all(c['target_amount']==Decimal('1200.00') for c in calls)
    assert inputs[0] is inputs[1] is service.blocker_transition_fixture()
    before,after=produced
    assert before.request==after.request and before.assumptions==after.assumptions
    assert before.items[0]==after.items[0]
    a,b=before.items[1],after.items[1]
    assert a.selection.goal.target_amount is None and a.selection.goal.current_amount is None
    assert b.selection.goal.target_amount==Decimal('100.00') and b.selection.goal.current_amount is None
    assert replace(b.selection.goal,target_amount=None)==a.selection.goal
    assert a.availability.value==b.availability.value=='UNAVAILABLE'
    assert a.impediment.value=='TARGET_MISSING' and b.impediment.value=='CURRENT_AMOUNT_MISSING'
    assert a.comparison is b.comparison is None
    r=response['certified_recovery']
    assert r['supplied_fact']['field']=='target_amount' and r['supplied_fact']['value']=='100.00'
    assert r['before'][1]['goal_id']==r['after'][1]['goal_id']==r['supplied_fact']['goal_id']
    for state in ('before','after'):
        goal=r[state][1]
        assert goal['initial_amount'] is None and goal['comparison'] is None
        assert goal['distributions'] is None and goal['difference'] is None
        assert goal['allocations']=={'A':'50.00','B':'50.00'}
        assert r[state][0]['distributions']['A']['final_wealth']=='0.00'
        assert r[state][0]['distributions']['B']['months_required'] is None
    for summary in after.request.summaries:
        assert (summary.allocated_total,summary.unallocated_amount,summary.exceeded_amount)==(Decimal('50'),Decimal('950'),Decimal('0'))
    old=deepcopy(response['certified_inputs']['before']);new=deepcopy(response['certified_inputs']['after'])
    new['goals'][1]['target_amount']=None;assert new==old
    assert r['before'][0]==r['after'][0]
    assert all(row['validation']['status']=='VALIDATED' for row in response['results'])
    assert not {'winner','ranking','tokens','cost','latency'} & response.keys()


@pytest.mark.parametrize('scenario,category,field,expected,found',[
    ('COMPLETE_RECOVERY_INVENTED','FACTUAL','recovery.after[1].availability','UNAVAILABLE','AVAILABLE'),
    ('INCORRECT_PRIORITY','FACTUAL','recovery.before[1].impediment_code','TARGET_MISSING','CURRENT_AMOUNT_MISSING'),
    ('STALE_IMPEDIMENT','FACTUAL','recovery.after[1].impediment_code','CURRENT_AMOUNT_MISSING','TARGET_MISSING'),
    ('INVENTED_MONEY','FACTUAL','recovery.after[1].comparison','null','dict'),
    ('MISSING_FIELD','STRUCTURAL','recovery.after[1].impediment_code',None,None),
    ('UNSUPPORTED_CLAIM','UNSUPPORTED','claims[0].recovery.after[1].probability_of_achievement',None,'1'),
])
def test_diagnostics_keep_unavailable_reference_independent(scenario,category,field,expected,found):
    response=service.compare_fixture(ID,scenario=scenario)
    assert response==service.compare_fixture(ID,scenario=scenario)
    offline,online=response['results'];assert offline['validation']['status']=='VALIDATED'
    error,=online['validation']['diagnostics']
    assert (error['failure_class'],error['field'],error['expected'],error['found'])==(category,field,expected,found)
    assert error['evidence_reference']==ID
    assert online['validation']['status']==('UNSUPPORTED' if category=='UNSUPPORTED' else 'REJECTED')
    assert online['explanation'] is None and online['recovery'] is None and online['goal_effects']==[] and online['facts']=={}
    assert response['certified_recovery']==service.compare_fixture(ID)['certified_recovery']


@pytest.mark.parametrize('value,code',[(0,'INVALID_TYPE_FORMAT'),(False,'INVALID_TYPE_FORMAT'),
    ('0','INVALID_TYPE_FORMAT'),('0.00','FACT_MISMATCH'),('100.00','FACT_MISMATCH')])
def test_missing_target_has_strict_nullable_money_contract(value,code):
    fixture=service.blocker_transition_fixture();row=service.simulated_adapter(service.ADAPTERS[0],fixture)
    row['recovery']['before'][1]['target_amount']=value
    errors=diagnose(row,adapter=service.ADAPTERS[0],fixture=fixture,allowed_explanation=fixture.explanations[0])
    assert errors[0]['code']==code
    assert errors[0]['field']=='recovery.before[1].target_amount'


def test_omission_is_not_explicit_null_and_defensive_copies():
    fixture=service.blocker_transition_fixture();row=service.simulated_adapter(service.ADAPTERS[0],fixture)
    del row['recovery']['before'][1]['target_amount']
    assert diagnose(row,adapter=service.ADAPTERS[0],fixture=fixture,allowed_explanation=fixture.explanations[0])[0]['code']=='MISSING_REQUIRED_FIELD'
    assert service.compare_fixture(ID)['certified_recovery']['before'][1]['target_amount'] is None
    with pytest.raises(FrozenInstanceError):fixture.recovery_json='{}'
    with pytest.raises(service.FixtureUnavailable):service.simulated_adapter(service.ADAPTERS[0],replace(fixture,recovery_json='{}'))
    response=service.compare_fixture(ID);expected=deepcopy(response)
    response['certified_recovery']['after'][1]['comparison']={}
    response['results'][0]['recovery']['before'][1]['target_amount']='0.00'
    assert service.compare_fixture(ID)==expected


def test_inconsistent_service_result_refuses_fixture(monkeypatch):
    from backend.domains.planning.goal_budget import GoalBudgetPreviewService
    service.unavailable_goal_fixture();preview=GoalBudgetPreviewService.preview
    def inconsistent(self,*args):
        result=preview(self,*args)
        return replace(result,items=(result.items[0],replace(result.items[1],impediment=None)))
    service.blocker_transition_fixture.cache_clear()
    monkeypatch.setattr(GoalBudgetPreviewService,'preview',inconsistent)
    try:
        with pytest.raises(service.FixtureUnavailable):service.blocker_transition_fixture()
    finally:service.blocker_transition_fixture.cache_clear()


def test_api_readonly_closed_auth_and_environment(monkeypatch):
    def deny(*a,**kw):raise AssertionError('No database or provider')
    from backend.integrations.ai.fake_provider import DeterministicFakeAIProvider
    monkeypatch.setattr(DeterministicFakeAIProvider,'generate',deny);monkeypatch.setattr(sqlite3,'connect',deny)
    app=FastAPI();app.include_router(router,prefix='/api/v1');client=TestClient(app)
    path='/api/v1/planning/ai-lab/comparison';params={'fixture':ID}
    assert client.get(path,params=params).status_code==401
    app.dependency_overrides[get_current_user]=lambda:synthetic_scenario().principal
    monkeypatch.setattr(settings,'ENVIRONMENT','development');monkeypatch.setattr(settings,'PLANNING_COMPARISON_DEMO_ENABLED',False)
    assert client.get(path,params=params).status_code==503
    monkeypatch.setattr(settings,'PLANNING_COMPARISON_DEMO_ENABLED',True);monkeypatch.setattr(settings,'ENVIRONMENT','production')
    assert client.get(path,params=params).status_code==503
    monkeypatch.setattr(settings,'ENVIRONMENT','development')
    for scenario in service.BLOCKER_SCENARIOS:
        response=client.get(path,params={**params,'scenario':scenario})
        assert response.status_code==200 and response.json()==service.compare_fixture(ID,scenario=scenario)
    for extra in ({'target_amount':'100'},{'model':'LIVE'},{'fixture':'../../private'},{'scenario':'PREMATURE_RECOVERY'}):
        assert client.get(path,params={**params,**extra}).status_code in (404,422)
    assert client.post(path,json={'target_amount':'100'}).status_code==405
    assert type(settings).model_fields['PLANNING_COMPARISON_DEMO_ENABLED'].default is False


def test_frontend_golden_contract_matches_real_service():
    directory=Path(__file__).resolve().parents[2]/'frontend/src/app/wealth-intelligence/planning/components'
    assert json.loads((directory/'blockerTransitionFixture.json').read_text(encoding='utf8'))==service.compare_fixture(ID)
    expected={s:service.compare_fixture(ID,scenario=s)['results'][1]['validation'] for s in service.BLOCKER_SCENARIOS if s!='VALID'}
    assert json.loads((directory/'blockerTransitionDiagnostics.json').read_text(encoding='utf8'))==expected

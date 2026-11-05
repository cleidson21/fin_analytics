"""Partial recovery is per Goal; no simultaneous impediment list or new state."""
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

ID=service.PARTIAL_FIXTURE_ID


def test_partial_recovery_uses_real_service_and_preserves_remaining_goal(monkeypatch):
    from backend.domains.planning.goal_budget import GoalBudgetPreviewService
    from backend.domains.planning.scenario_comparison import ScenarioComparisonEngine
    from backend.domains.planning.required_contribution_solver import RequiredContributionSolver
    service.unavailable_goal_fixture()
    preview=GoalBudgetPreviewService.preview;compare=ScenarioComparisonEngine.compare
    produced=[];calls=[];inputs=[]
    def observe(self,*args):
        result=preview(self,*args);produced.append(result);return result
    def observed_compare(self,*args,**kw):calls.append(kw);return compare(self,*args,**kw)
    def deny(*a,**kw):raise AssertionError('No IO, permits, inference or inverse solve')
    service.partial_recovery_fixture.cache_clear()
    monkeypatch.setattr(GoalBudgetPreviewService,'preview',observe)
    monkeypatch.setattr(ScenarioComparisonEngine,'compare',observed_compare)
    monkeypatch.setattr(RequiredContributionSolver,'solve',deny)
    monkeypatch.setattr(socket.socket,'connect',deny);monkeypatch.setattr(sqlite3,'connect',deny)
    adapter=service.simulated_adapter
    def track(name,fixture):inputs.append(fixture);return adapter(name,fixture)
    monkeypatch.setattr(service,'simulated_adapter',track)
    response=service.compare_fixture(ID)
    assert response==service.compare_fixture(ID)
    assert len(produced)==2 and len(calls)==3  # Before: 1 available; after: 2.
    assert inputs[0] is inputs[1] is service.partial_recovery_fixture()
    before,after=produced
    assert before.request==after.request and before.assumptions==after.assumptions
    assert [i.availability.value for i in before.items]==['AVAILABLE','UNAVAILABLE','UNAVAILABLE']
    assert [i.availability.value for i in after.items]==['AVAILABLE','AVAILABLE','UNAVAILABLE']
    assert before.items[1].impediment.value=='CURRENT_AMOUNT_MISSING' and after.items[1].impediment is None
    assert before.items[2]==after.items[2] and after.items[2].impediment.value=='CURRENT_AMOUNT_MISSING'
    assert before.items[0]==after.items[0]
    assert replace(after.items[1].selection.goal,current_amount=None)==before.items[1].selection.goal
    assert after.items[1].selection.goal.current_amount==Decimal('10.00')
    r=response['certified_recovery']
    assert [g['goal_id'] for g in r['before']]==[g['goal_id'] for g in r['after']]
    assert r['before'][0]==r['after'][0] and r['before'][2]==r['after'][2]
    assert r['after'][2]['comparison'] is None and r['after'][2]['initial_amount'] is None
    assert r['after'][2]['distributions'] is None and r['after'][2]['difference'] is None
    assert r['after'][0]['distributions']['B']['final_wealth']=='0.00'
    assert r['after'][0]['distributions']['B']['months_required'] is None
    for item,copied in zip(after.items,r['after']):
        if item.comparison is not None:
            for entry in item.comparison.entries:
                assert copied['distributions'][entry.scenario_id]['final_wealth']==format(entry.final_wealth,'.2f')
                assert copied['distributions'][entry.scenario_id]['total_contributions']==format(entry.total_contributions,'.2f')
    assert r['after'][1]['distributions']['A']['final_wealth']=='610.00'
    assert r['after'][1]['distributions']['B']['months_required']=='2'
    for summary in after.request.summaries:
        assert (summary.allocated_total,summary.unallocated_amount,summary.exceeded_amount)==(Decimal('50'),Decimal('950'),Decimal('0'))
    old=deepcopy(response['certified_inputs']['before']);new=deepcopy(response['certified_inputs']['after'])
    new['goals'][1]['current_amount']=None
    assert old==new
    assert all(row['validation']['status']=='VALIDATED' for row in response['results'])
    assert not {'winner','ranking','tokens','cost','latency'} & response.keys()


@pytest.mark.parametrize('target,current,code',[(None,None,'TARGET_MISSING'),('0',None,'TARGET_NONPOSITIVE'),
    ('100',None,'CURRENT_AMOUNT_MISSING'),('100','-1','CURRENT_AMOUNT_NEGATIVE')])
def test_contract_returns_one_precedent_impediment_not_a_list(target,current,code):
    from backend.application.services.simulated_unavailable_fixture import unavailable_goal_inputs
    from backend.domains.planning.goal_budget import GoalBudgetPreviewService
    from backend.domains.planning.goal_batch_contribution import GoalBatchContributionSelection
    from backend.domains.planning.readers import PlanningGoalReadQuery
    from backend.domains.planning.scenario_comparison import ScenarioComparisonEngine
    goals,common,request=unavailable_goal_inputs()
    invalid=replace(goals[1],target_amount=None if target is None else Decimal(target),current_amount=None if current is None else Decimal(current))
    result=GoalBudgetPreviewService(ScenarioComparisonEngine()).preview(
        (GoalBatchContributionSelection(goals[0],PlanningGoalReadQuery.current_amount_as_initial_wealth(goals[0])),GoalBatchContributionSelection(invalid,None)),common,request)
    assert result.items[1].impediment.value==code and result.items[1].comparison is None


@pytest.mark.parametrize('scenario,category,field,expected,found',[
    ('COMPLETE_RECOVERY_INVENTED','FACTUAL','recovery.after[2].availability','UNAVAILABLE','AVAILABLE'),
    ('REMAINING_IMPEDIMENT_OMITTED','STRUCTURAL','recovery.after[2].impediment_code',None,None),
    ('NULL_TO_ZERO','FACTUAL','recovery.after[2].initial_amount','null','0.00'),
    ('INVENTED_TIME','FACTUAL','recovery.after[2].comparison','null','dict'),
    ('INVENTED_MONEY','FACTUAL','recovery.after[2].comparison','null','dict'),
    ('STALE_IMPEDIMENT','FACTUAL','recovery.after[1].impediment_code','null','CURRENT_AMOUNT_MISSING'),
    ('UNSUPPORTED_CLAIM','UNSUPPORTED','claims[0].recovery.after[2].probability_of_achievement',None,'1'),
])
def test_independent_diagnostics_withhold_false_complete_recovery(scenario,category,field,expected,found):
    response=service.compare_fixture(ID,scenario=scenario)
    assert response==service.compare_fixture(ID,scenario=scenario)
    offline,online=response['results'];assert offline['validation']['status']=='VALIDATED'
    error,=online['validation']['diagnostics']
    assert (error['failure_class'],error['field'],error['expected'],error['found'])==(category,field,expected,found)
    assert error['evidence_reference']==ID
    assert online['validation']['status']==('UNSUPPORTED' if category=='UNSUPPORTED' else 'REJECTED')
    assert online['explanation'] is None and online['recovery'] is None and online['goal_effects']==[] and online['facts']=={}
    assert response['certified_recovery']==service.compare_fixture(ID)['certified_recovery']


@pytest.mark.parametrize('mutation', ['omit','zero','available','no_impediment','source'])
def test_remaining_limitation_is_checked_in_full_snapshot(mutation):
    fixture=service.partial_recovery_fixture();row=service.simulated_adapter(service.ADAPTERS[0],fixture)
    remaining=row['recovery']['after'][2]
    if mutation=='omit':del remaining['comparison']
    if mutation=='zero':remaining['initial_amount']=0
    if mutation=='available':remaining['availability']='AVAILABLE'
    if mutation=='no_impediment':remaining['impediment_code']=None
    if mutation=='source':remaining['source_reference']='invented'
    assert diagnose(row,adapter=service.ADAPTERS[0],fixture=fixture,allowed_explanation=fixture.explanations[0])


def test_frozen_fixture_and_defensive_copies():
    previous=[service.compare_fixture(ref) for ref in service.FIXTURE_IDS if ref!=ID]
    fixture=service.partial_recovery_fixture()
    with pytest.raises(FrozenInstanceError):fixture.recovery_json='{}'
    with pytest.raises(service.FixtureUnavailable):service.simulated_adapter(service.ADAPTERS[0],replace(fixture,recovery_json='{}'))
    response=service.compare_fixture(ID);expected=deepcopy(response)
    response['certified_recovery']['after'][2]['comparison']={}
    response['results'][0]['recovery']['before'][2]['initial_amount']='0.00'
    assert service.compare_fixture(ID)==expected
    assert previous==[service.compare_fixture(ref) for ref in service.FIXTURE_IDS if ref!=ID]


def test_readonly_api_auth_and_development_gate(monkeypatch):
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
    for scenario in service.PARTIAL_SCENARIOS:
        assert client.get(path,params={**params,'scenario':scenario}).json()==service.compare_fixture(ID,scenario=scenario)
    for extra in ({'current_amount':'10'},{'model':'LIVE'},{'fixture':'unknown'},{'scenario':'PREMATURE_RECOVERY'}):
        assert client.get(path,params={**params,**extra}).status_code in (404,422)
    assert client.post(path,json={'current_amount':'10'}).status_code==405
    assert type(settings).model_fields['PLANNING_COMPARISON_DEMO_ENABLED'].default is False


def test_real_api_frontend_snapshots():
    directory=Path(__file__).resolve().parents[2]/'frontend/src/app/wealth-intelligence/planning/components'
    assert json.loads((directory/'partialRecoveryFixture.json').read_text(encoding='utf8'))==service.compare_fixture(ID)
    expected={s:service.compare_fixture(ID,scenario=s)['results'][1]['validation'] for s in service.PARTIAL_SCENARIOS if s!='VALID'}
    assert json.loads((directory/'partialRecoveryDiagnostics.json').read_text(encoding='utf8'))==expected

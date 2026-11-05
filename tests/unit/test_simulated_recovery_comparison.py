"""R4-G.6: source completeness is not financial performance."""
from copy import deepcopy
from dataclasses import FrozenInstanceError, replace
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

ID=service.RECOVERY_FIXTURE_ID


def test_recovery_reuses_service_with_only_one_supplied_fact(monkeypatch):
    from backend.domains.planning.goal_budget import GoalBudgetPreviewService
    from backend.domains.planning.scenario_comparison import ScenarioComparisonEngine
    from backend.domains.planning.required_contribution_solver import RequiredContributionSolver
    from backend.application.services.simulated_unavailable_fixture import unavailable_goal_inputs
    before=service.unavailable_goal_fixture()
    original=service.compare_fixture(before.reference)
    goals,assumptions,request=unavailable_goal_inputs()
    preview=GoalBudgetPreviewService.preview;compare=ScenarioComparisonEngine.compare
    produced=[];calls=[];adapter_inputs=[]
    def observe(self,*args):
        result=preview(self,*args);produced.append(result);return result
    def observed_compare(self,*args,**kwargs):
        calls.append(kwargs);return compare(self,*args,**kwargs)
    def deny(*a,**kw):raise AssertionError('No network, SQLite or inverse solve')
    service.recovery_fixture.cache_clear()
    monkeypatch.setattr(GoalBudgetPreviewService,'preview',observe)
    monkeypatch.setattr(ScenarioComparisonEngine,'compare',observed_compare)
    monkeypatch.setattr(RequiredContributionSolver,'solve',deny)
    monkeypatch.setattr(socket.socket,'connect',deny);monkeypatch.setattr(sqlite3,'connect',deny)
    adapter=service.simulated_adapter
    def track(name,fixture):adapter_inputs.append(fixture);return adapter(name,fixture)
    monkeypatch.setattr(service,'simulated_adapter',track)
    response=service.compare_fixture(ID)
    assert response==service.compare_fixture(ID)
    assert len(produced)==1 and len(calls)==2
    assert adapter_inputs[0] is adapter_inputs[1] is service.recovery_fixture()
    result=produced[0]
    assert result.assumptions==assumptions and result.request==request
    assert result.items[0].selection.goal==goals[0]
    assert replace(result.items[1].selection.goal,current_amount=None)==goals[1]
    assert result.items[1].selection.goal.current_amount==Decimal('10.00')
    for call in calls:
        a,b=call['scenarios'];assert a.initial_wealth_fact is b.initial_wealth_fact
    recovery=response['certified_recovery']
    assert recovery['before']==original['certified_goal_effects']
    assert recovery['after']==response['certified_goal_effects']
    assert recovery['before'][1]['goal_id']==recovery['after'][1]['goal_id']==recovery['supplied_fact']['goal_id']
    assert recovery['before'][1]['comparison'] is None
    assert recovery['after'][1]['availability']=='AVAILABLE' and recovery['after'][1]['impediment_code'] is None
    for item,effect in zip(result.items,recovery['after']):
        for entry in item.comparison.entries:
            copied=effect['distributions'][entry.scenario_id]
            assert copied['final_wealth']==format(entry.final_wealth,'.2f')
            assert copied['total_contributions']==format(entry.total_contributions,'.2f')
    recovered=recovery['after'][1]['distributions']['B']
    assert (recovered['final_wealth'],recovered['total_contributions'],recovered['months_required'],recovered['achievement_date'])==('610.00','600.00','2','2026-12-31')
    zero=recovery['after'][0]
    assert zero['distributions']['A']['final_wealth']=='0.00'
    assert zero['distributions']['A']['months_required'] is None
    assert zero['distributions']['B']['achievement_date'] is None
    assert zero['difference']['months_saved_or_lost'] is None
    assert response['certified_budget_facts']==original['certified_budget_facts']
    old_inputs=json.loads(before.inputs_json);new_inputs=response['certified_inputs']
    assert new_inputs['goals'][1]['current_amount']=='10.00'
    new_inputs['goals'][1]['current_amount']=None
    assert new_inputs==old_inputs
    assert service.compare_fixture(before.reference)==original
    assert all(r['validation']['status']=='VALIDATED' for r in response['results'])
    assert not {'ranking','winner','score','latency','tokens','cost'} & response.keys()


@pytest.mark.parametrize('scenario,index,category,field,expected,found',[
    ('PREMATURE_RECOVERY',1,'FACTUAL','recovery.before[1].availability','UNAVAILABLE','AVAILABLE'),
    ('RECOVERED_VALUE_MISMATCH',1,'FACTUAL','recovery.after[1].distributions.B.final_wealth','610.00','999.00'),
    ('STALE_IMPEDIMENT',1,'FACTUAL','recovery.after[1].impediment_code','null','CURRENT_AMOUNT_MISSING'),
    ('INVENTED_REMAINING_TIME',1,'FACTUAL','recovery.after[0].distributions.B.months_required','null','0'),
    ('MISSING_FIELD',0,'STRUCTURAL','recovery.before[1].comparison',None,None),
    ('INVALID_TYPE',1,'STRUCTURAL','recovery.after[1].initial_amount','canonical string or allowed null','int'),
    ('UNSUPPORTED_CLAIM',1,'UNSUPPORTED','claims[0].recovery.after[0].probability_of_achievement',None,'1'),
])
def test_diagnostics_do_not_publish_false_recovery(scenario,index,category,field,expected,found):
    response=service.compare_fixture(ID,scenario=scenario)
    assert response==service.compare_fixture(ID,scenario=scenario)
    row=response['results'][index]
    reason,=row['validation']['diagnostics']
    assert (reason['failure_class'],reason['field'],reason['expected'],reason['found'])==(category,field,expected,found)
    assert reason['evidence_reference']==ID
    assert row['validation']['status']==('UNSUPPORTED' if category=='UNSUPPORTED' else 'REJECTED')
    assert row['facts']=={} and row['goal_effects']==[] and row['recovery'] is None and row['explanation'] is None
    assert response['results'][1-index]['validation']['status']=='VALIDATED'
    assert response['certified_recovery']==service.compare_fixture(ID)['certified_recovery']


@pytest.mark.parametrize('field,value', [('initial_amount',None),('initial_amount','0.00'),('availability','UNAVAILABLE'),
    ('source_reference','invented'),('impediment_code','CURRENT_AMOUNT_MISSING')])
def test_complete_snapshot_is_validated_not_adapter_self_declaration(field,value):
    fixture=service.recovery_fixture();row=service.simulated_adapter(service.ADAPTERS[0],fixture)
    row['recovery']['after'][1][field]=value
    errors=diagnose(row,adapter=service.ADAPTERS[0],fixture=fixture,allowed_explanation=fixture.explanations[0])
    assert errors and errors[0]['code']=='FACT_MISMATCH'


def test_frozen_fixture_defensive_copies_and_closed_selection():
    fixture=service.recovery_fixture()
    with pytest.raises(FrozenInstanceError):fixture.recovery_json='{}'
    with pytest.raises(service.FixtureUnavailable):service.simulated_adapter(service.ADAPTERS[0],replace(fixture,recovery_json='{}'))
    response=service.compare_fixture(ID);expected=deepcopy(response)
    response['results'][0]['recovery']['before'][1]['initial_amount']='0.00'
    response['certified_recovery']['after'][1]['distributions']['B']['final_wealth']='999.00'
    assert service.compare_fixture(ID)==expected
    with pytest.raises(service.UnknownScenario):service.compare_fixture(ID,scenario='NULL_TO_ZERO')


def test_readonly_auth_flag_production_and_no_io(monkeypatch):
    def deny(*a,**kw):raise AssertionError('No network, database, permits or provider')
    from backend.integrations.ai.fake_provider import DeterministicFakeAIProvider
    monkeypatch.setattr(DeterministicFakeAIProvider,'generate',deny)
    connect=socket.socket.connect
    def local_event_loop_only(sock,address):
        if not isinstance(address,tuple) or address[0] not in ('127.0.0.1','::1'):deny()
        return connect(sock,address)
    monkeypatch.setattr(socket.socket,'connect',local_event_loop_only);monkeypatch.setattr(sqlite3,'connect',deny)
    app=FastAPI();app.include_router(router,prefix='/api/v1');client=TestClient(app)
    path='/api/v1/planning/ai-lab/comparison';params={'fixture':ID}
    assert client.get(path,params=params).status_code==401
    app.dependency_overrides[get_current_user]=lambda:synthetic_scenario().principal
    monkeypatch.setattr(settings,'ENVIRONMENT','development');monkeypatch.setattr(settings,'PLANNING_COMPARISON_DEMO_ENABLED',False)
    assert client.get(path,params=params).status_code==503
    monkeypatch.setattr(settings,'PLANNING_COMPARISON_DEMO_ENABLED',True);monkeypatch.setattr(settings,'ENVIRONMENT','production')
    assert client.get(path,params=params).status_code==503
    monkeypatch.setattr(settings,'ENVIRONMENT','development')
    for scenario in service.RECOVERY_SCENARIOS:
        assert client.get(path,params={**params,'scenario':scenario}).json()==service.compare_fixture(ID,scenario=scenario)
    assert client.get(path,params={**params,'current_amount':'20'}).status_code==422
    assert client.post(path,json={'current_amount':'20'}).status_code==405
    assert type(settings).model_fields['PLANNING_COMPARISON_DEMO_ENABLED'].default is False


def test_frontend_recovery_snapshot():
    path=Path(__file__).resolve().parents[2]/'frontend/src/app/wealth-intelligence/planning/components/recoveryComparisonFixture.json'
    assert json.loads(path.read_text(encoding='utf8'))=={s:service.compare_fixture(ID,scenario=s) for s in service.RECOVERY_SCENARIOS}


def test_missing_recovery_in_service_output_never_fabricates_availability(monkeypatch):
    from backend.domains.planning.goal_budget import GoalBudgetPreviewService
    service.unavailable_goal_fixture()  # Preserve the independent before state.
    original=GoalBudgetPreviewService.preview
    def incomplete(self,*args):
        result=original(self,*args)
        return replace(result,items=(result.items[0],replace(result.items[1],comparison=None)))
    service.recovery_fixture.cache_clear()
    monkeypatch.setattr(GoalBudgetPreviewService,'preview',incomplete)
    try:
        with pytest.raises(service.FixtureUnavailable):service.recovery_fixture()
    finally:service.recovery_fixture.cache_clear()

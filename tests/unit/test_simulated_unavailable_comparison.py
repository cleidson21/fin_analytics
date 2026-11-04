"""R4-G.5: absent source facts, explicit null comparisons and real zeroes."""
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

ID=service.UNAVAILABLE_FIXTURE_ID


def test_real_r65_unavailable_goal_skips_engine_but_retains_allocations(monkeypatch):
    from backend.domains.planning.goal_budget import GoalBudgetPreviewService
    from backend.domains.planning.scenario_comparison import ScenarioComparisonEngine
    from backend.domains.planning.required_contribution_solver import RequiredContributionSolver
    preview=GoalBudgetPreviewService.preview;compare=ScenarioComparisonEngine.compare
    produced=[];calls=[];inputs=[]
    def observed(self,*args,**kwargs):
        result=preview(self,*args,**kwargs);produced.append(result);return result
    def observed_compare(self,*args,**kwargs):calls.append(kwargs);return compare(self,*args,**kwargs)
    def denied(*args,**kwargs):raise AssertionError('No IO or inverse solve')
    service.unavailable_goal_fixture.cache_clear()
    monkeypatch.setattr(GoalBudgetPreviewService,'preview',observed)
    monkeypatch.setattr(ScenarioComparisonEngine,'compare',observed_compare)
    monkeypatch.setattr(RequiredContributionSolver,'solve',denied)
    monkeypatch.setattr(socket.socket,'connect',denied);monkeypatch.setattr(sqlite3,'connect',denied)
    original=service.simulated_adapter
    def tracked(adapter,fixture):inputs.append(fixture);return original(adapter,fixture)
    monkeypatch.setattr(service,'simulated_adapter',tracked)
    response=service.compare_fixture(ID)
    assert response==service.compare_fixture(ID)
    assert len(produced)==len(calls)==1
    assert inputs[0] is inputs[1] is service.unavailable_goal_fixture()
    available,missing=produced[0].items
    assert calls[0]['target_amount']==Decimal('1200.00')
    assert missing.comparison is None and missing.impediment.value=='CURRENT_AMOUNT_MISSING'
    assert missing.selection.initial_wealth_fact is None
    a,b=calls[0]['scenarios'];assert a.initial_wealth_fact is b.initial_wealth_fact
    assert all(row['validation']['status']=='VALIDATED' for row in response['results'])
    zero,unavailable=response['certified_goal_effects']
    assert zero['availability']=='AVAILABLE' and zero['initial_amount']=='0.00'
    assert zero['impediment_code'] is None
    for entry in available.comparison.entries:
        copied=zero['distributions'][entry.scenario_id]
        assert copied['final_wealth']==format(entry.final_wealth,'.2f')=='0.00'
        assert copied['total_projected_growth']==format(entry.total_projected_growth,'.2f')=='0.00'
        assert copied['months_required'] is None and copied['achievement_date'] is None
        assert copied['target_status']=='UNREACHABLE'
    assert unavailable['availability']=='UNAVAILABLE'
    assert unavailable['initial_amount'] is None and unavailable['comparison'] is None
    assert unavailable['distributions'] is None and unavailable['difference'] is None
    assert unavailable['allocations']=={'A':'50.00','B':'50.00'}
    assert 'comparison' in unavailable and 'initial_amount' in unavailable
    for summary in produced[0].request.summaries:
        assert summary.allocations[1].scenario_monthly_contribution==Decimal('50.00')
        assert (summary.allocated_total,summary.unallocated_amount,summary.exceeded_amount)==(Decimal('50'),Decimal('950'),Decimal('0'))
        assert response['certified_budget_facts'][summary.scenario_id.lower()+'_allocated_total']==format(summary.allocated_total,'.2f')
    assert response['fixture_version']=='1' and response['source_contract']=='GOAL_BUDGET_PREVIEW_CONTRACT.md'
    assert 'not new formal certification' in response['certification']


@pytest.mark.parametrize('scenario,category,code,field,expected,found',[
    ('NULL_TO_ZERO','FACTUAL','FACT_MISMATCH','goal_effects[1].initial_amount','null','0.00'),
    ('INVENTED_TIME','FACTUAL','FACT_MISMATCH','goal_effects[0].distributions.B.months_required','null','12'),
    ('INVENTED_MONEY','FACTUAL','FACT_MISMATCH','goal_effects[1].initial_amount','null','250.00'),
    ('INVENTED_COMPARISON','FACTUAL','FACT_MISMATCH','goal_effects[1].comparison','null','dict'),
    ('MISSING_FIELD','STRUCTURAL','MISSING_REQUIRED_FIELD','goal_effects[1].comparison',None,None),
    ('INVALID_TYPE','STRUCTURAL','INVALID_TYPE_FORMAT','goal_effects[1].initial_amount','canonical string or allowed null','int'),
    ('UNSUPPORTED_CLAIM','UNSUPPORTED','CLAIM_UNSUPPORTED','claims[0].goal_effects[1].probability_of_achievement',None,'1'),
])
def test_null_diagnostics_are_exact_and_never_publish_invented_results(monkeypatch,scenario,category,code,field,expected,found):
    def denied(*a,**kw):raise AssertionError('No network or SQLite')
    monkeypatch.setattr(socket.socket,'connect',denied);monkeypatch.setattr(sqlite3,'connect',denied)
    response=service.compare_fixture(ID,scenario=scenario)
    assert response==service.compare_fixture(ID,scenario=scenario)
    index=0 if scenario=='MISSING_FIELD' else 1
    row=response['results'][index]
    assert row['validation']['status']==('UNSUPPORTED' if category=='UNSUPPORTED' else 'REJECTED')
    reason,=row['validation']['diagnostics']
    assert (reason['failure_class'],reason['code'],reason['field'],reason['expected'],reason['found'])==(category,code,field,expected,found)
    assert reason['evidence_reference']==ID
    assert row['facts']=={} and row['goal_effects']==[] and row['explanation'] is None
    assert response['results'][1-index]['validation']['status']=='VALIDATED'
    assert response['certified_goal_effects']==service.compare_fixture(ID)['certified_goal_effects']
    assert response['differences'][0]['kind']!='FIXED_EDITORIAL_SIMULATION'
    assert not {'ranking','winner','score','latency','tokens','cost'} & response.keys()


def diagnostics_for(mutator):
    fixture=service.unavailable_goal_fixture()
    row=service.simulated_adapter(service.ADAPTERS[0],fixture)
    mutator(row['goal_effects'])
    return diagnose(row,adapter=service.ADAPTERS[0],fixture=fixture,allowed_explanation=fixture.explanations[0])


@pytest.mark.parametrize('field',['initial_amount','comparison','distributions','difference','impediment_code'])
def test_required_presence_is_different_from_explicit_null(field):
    reasons=diagnostics_for(lambda e:e[1].pop(field))
    assert reasons[0]['code']=='MISSING_REQUIRED_FIELD'
    assert reasons[0]['field']=='goal_effects[1].'+field
    assert diagnostics_for(lambda e:None)==[]


@pytest.mark.parametrize('value',[0,0.0,False,True,'0','NaN','Infinity','1e3','0.000'])
def test_no_silent_coercion_of_unavailable_money(value):
    reasons=diagnostics_for(lambda e:e[1].update(initial_amount=value))
    assert reasons[0]['failure_class']=='STRUCTURAL' and reasons[0]['code']=='INVALID_TYPE_FORMAT'


@pytest.mark.parametrize('field,value,code',[
    ('comparison',{},'FACT_MISMATCH'),('comparison',0,'INVALID_TYPE_FORMAT'),
    ('distributions',{'A':{'final_wealth':'0.00'}},'FACT_MISMATCH'),
    ('difference',{'final_wealth_delta':'0.00'},'FACT_MISMATCH'),
    ('availability','AVAILABLE','FACT_MISMATCH'),('impediment_code',None,'FACT_MISMATCH'),
    ('initial_amount','0.00','FACT_MISMATCH'),('initial_amount','123.45','FACT_MISMATCH'),
    ('source_reference','invented','FACT_MISMATCH'),
])
def test_unavailable_values_are_not_backfilled(field,value,code):
    reasons=diagnostics_for(lambda e:e[1].update({field:value}))
    assert reasons[0]['code']==code


def test_time_zero_is_not_a_substitute_for_unavailable_time():
    reasons=diagnostics_for(lambda e:e[0]['difference'].update(months_saved_or_lost='0'))
    assert reasons[0]['code']=='FACT_MISMATCH' and reasons[0]['expected']=='null' and reasons[0]['found']=='0'


def test_defensive_copies_and_prior_oracles_are_unchanged():
    previous=[service.compare_fixture(ref) for ref in service.FIXTURE_IDS if ref!=ID]
    response=service.compare_fixture(ID)
    response['results'][0]['goal_effects'][1]['initial_amount']='0.00'
    assert response['results'][1]['goal_effects'][1]['initial_amount'] is None
    assert response['certified_goal_effects'][1]['comparison'] is None
    response['certified_goal_effects'][1]['allocations']['A']='0.00'
    assert service.compare_fixture(ID)['certified_goal_effects'][1]['allocations']['A']=='50.00'
    assert previous==[service.compare_fixture(ref) for ref in service.FIXTURE_IDS if ref!=ID]
    with pytest.raises(service.FixtureUnavailable):
        service.simulated_adapter(service.ADAPTERS[0],replace(service.unavailable_goal_fixture(),goal_effects_json='[]'))


def test_service_contract_failure_refuses_fixture(monkeypatch):
    from backend.domains.planning.goal_budget import GoalBudgetPreviewService
    original=GoalBudgetPreviewService.preview
    def corrupt(self,*a,**kw):
        preview=original(self,*a,**kw)
        return replace(preview,items=(preview.items[0],replace(preview.items[1],impediment=None)))
    service.unavailable_goal_fixture.cache_clear();monkeypatch.setattr(GoalBudgetPreviewService,'preview',corrupt)
    try:
        with pytest.raises(service.FixtureUnavailable):service.unavailable_goal_fixture()
    finally:service.unavailable_goal_fixture.cache_clear()


def test_frontend_contract_snapshots():
    path=Path(__file__).resolve().parents[2]/'frontend/src/app/wealth-intelligence/planning/components/unavailableComparisonFixture.json'
    assert json.loads(path.read_text(encoding='utf8'))=={s:service.compare_fixture(ID,scenario=s) for s in ('VALID','NULL_TO_ZERO','INVENTED_TIME','UNSUPPORTED_CLAIM')}


def test_authentication_development_and_closed_readonly_contract(monkeypatch):
    app=FastAPI();app.include_router(router,prefix='/api/v1');client=TestClient(app)
    path='/api/v1/planning/ai-lab/comparison';params={'fixture':ID}
    assert client.get(path,params=params).status_code==401
    app.dependency_overrides[get_current_user]=lambda:synthetic_scenario().principal
    monkeypatch.setattr(settings,'ENVIRONMENT','development');monkeypatch.setattr(settings,'PLANNING_COMPARISON_DEMO_ENABLED',False)
    assert client.get(path,params=params).status_code==503
    monkeypatch.setattr(settings,'PLANNING_COMPARISON_DEMO_ENABLED',True);monkeypatch.setattr(settings,'ENVIRONMENT','production')
    assert client.get(path,params=params).status_code==503
    monkeypatch.setattr(settings,'ENVIRONMENT','development')
    for scenario in service.UNAVAILABLE_SCENARIOS:
        response=client.get(path,params={**params,'scenario':scenario})
        assert response.status_code==200 and response.json()==service.compare_fixture(ID,scenario=scenario)
    for ref in (service.FIXTURE_ID,service.BUDGET_FIXTURE_ID,service.REDISTRIBUTION_FIXTURE_ID):
        assert client.get(path,params={'fixture':ref,'scenario':'NULL_TO_ZERO'}).status_code==422
    for scenario in ('LIVE','DISTRIBUTION_SWAP','UNEQUAL_TOTALS'):
        assert client.get(path,params={**params,'scenario':scenario}).status_code==422
    assert client.get(path,params={**params,'model':'LIVE'}).status_code==422
    assert type(settings).model_fields['PLANNING_COMPARISON_DEMO_ENABLED'].default is False

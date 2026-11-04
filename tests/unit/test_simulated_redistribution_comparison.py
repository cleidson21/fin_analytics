"""R4-G.4: distributions A/B are independent of offline/online adapters."""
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

ID=service.REDISTRIBUTION_FIXTURE_ID


def test_service_effects_are_copied_without_inverse_recalculation_or_io(monkeypatch):
    from backend.domains.planning.scenario_comparison import ScenarioComparisonEngine
    from backend.domains.planning.goal_budget import GoalBudgetPreviewService
    from backend.domains.planning.required_contribution_solver import RequiredContributionSolver
    original=GoalBudgetPreviewService.preview; produced=[]; calls=[]
    compare=ScenarioComparisonEngine.compare
    def observed(self,*args,**kwargs):
        result=original(self,*args,**kwargs);produced.append(result);return result
    def observed_compare(self,*args,**kwargs):
        calls.append(kwargs);return compare(self,*args,**kwargs)
    def denied(*a,**k):raise AssertionError('No inverse solver, network or SQLite')
    service.redistribution_fixture.cache_clear()
    monkeypatch.setattr(GoalBudgetPreviewService,'preview',observed)
    monkeypatch.setattr(ScenarioComparisonEngine,'compare',observed_compare)
    monkeypatch.setattr(RequiredContributionSolver,'solve',denied)
    monkeypatch.setattr(socket.socket,'connect',denied);monkeypatch.setattr(sqlite3,'connect',denied)
    result=service.compare_fixture(ID)
    assert len(produced)==1 and len(calls)==2
    assert result==service.compare_fixture(ID) and len(calls)==2
    for call in calls:
        a,b=call['scenarios']
        assert a.initial_wealth_fact is b.initial_wealth_fact
        assert a.assumptions.scenario_monthly_contribution!=b.assumptions.scenario_monthly_contribution
    for effect,item in zip(result['certified_goal_effects'],produced[0].items):
        assert effect['goal_id']==str(item.selection.goal.goal_id)
        for entry in item.comparison.entries:
            output=effect['distributions'][entry.scenario_id]
            assert output['contribution']==format(entry.assumptions.scenario_monthly_contribution,'.2f')
            for key in ('final_wealth','total_contributions','total_projected_growth'):
                assert output[key]==format(getattr(entry,key),'.2f')
            achievement=entry.target_achievement_result
            assert output['target_status']==achievement.status.value
            assert output['months_required']==(None if achievement.months_required is None else str(achievement.months_required))
            assert output['achievement_date']==(None if achievement.achievement_date is None else achievement.achievement_date.isoformat())
        b=item.comparison.entries[1]
        assert effect['difference']['final_wealth_delta']==format(b.final_wealth_delta,'.2f')
        assert effect['difference']['total_contributions_delta']==format(b.total_contributions_delta,'.2f')
        assert effect['difference']['total_projected_growth_delta']==format(b.total_projected_growth_delta,'.2f')
        assert effect['difference']['months_saved_or_lost']==(None if b.months_saved_or_lost is None else str(b.months_saved_or_lost))
    facts=result['certified_budget_facts']
    assert [facts[k] for k in ('monthly_budget','a_allocated_total','b_allocated_total','a_exceeded_amount','b_exceeded_amount')]==['1000.00','150.00','150.00','0.00','0.00']
    assert 'not new formal certification' in result['certification']


def test_existing_oracle_and_distinct_dimensions_and_defensive_copies(monkeypatch):
    old=[service.compare_fixture(i) for i in (service.FIXTURE_ID,service.BUDGET_FIXTURE_ID)]
    original=service.simulated_adapter;seen=[]
    def tracked(adapter,fixture):seen.append(fixture);return original(adapter,fixture)
    monkeypatch.setattr(service,'simulated_adapter',tracked)
    result=service.compare_fixture(ID)
    assert seen[0] is seen[1] is service.redistribution_fixture()
    offline,online=result['results']
    assert offline['goal_effects']==online['goal_effects']==result['certified_goal_effects']
    goal2,goal1=result['certified_goal_effects']
    assert goal2['distributions']['A']['contribution']=='50.00' and goal2['distributions']['B']['contribution']=='100.00'
    assert goal2['difference']['final_wealth_delta']=='600.00' and goal2['difference']['months_saved_or_lost']=='6'
    assert goal1['difference']['final_wealth_delta']=='-600.00' and goal1['difference']['months_saved_or_lost'] is None
    assert goal1['distributions']['B']['target_status']=='NOT_REACHED_WITHIN_HORIZON'
    assert goal1['distributions']['B']['achievement_date'] is None
    assert not {'winner','ranking','score','tokens','cost','latency'} & result.keys()
    offline['goal_effects'][0]['distributions']['B']['final_wealth']='tampered'
    assert online['goal_effects'][0]['distributions']['B']['final_wealth']=='1200.00'
    assert result['certified_goal_effects'][0]['distributions']['B']['final_wealth']=='1200.00'
    result['certified_goal_effects'][0]['difference']['months_saved_or_lost']='tampered'
    assert service.compare_fixture(ID)['results'][0]['goal_effects'][0]['difference']['months_saved_or_lost']=='6'
    assert old==[service.compare_fixture(i) for i in (service.FIXTURE_ID,service.BUDGET_FIXTURE_ID)]
    with pytest.raises(service.FixtureUnavailable):
        original(service.ADAPTERS[0],replace(service.redistribution_fixture(),goal_effects_json='[]'))


@pytest.mark.parametrize('scenario,code,field',[
    ('FINANCIAL_MISMATCH','FACT_MISMATCH','goal_effects[0].distributions.B.final_wealth'),
    ('MISSING_FIELD','MISSING_REQUIRED_FIELD','goal_effects[0].distributions.B.contribution'),
    ('INVALID_TYPE','INVALID_TYPE_FORMAT','goal_effects[0].distributions.B.final_wealth'),
    ('CONTRADICTORY_CLAIM','CLAIM_CONTRADICTION','claims[0].goal_effects[0].distributions.B.final_wealth'),
    ('SEMANTIC_CHANGE','CLAIM_CONTRADICTION','claims[0].goal_effects[0].difference.final_wealth_delta'),
    ('UNEQUAL_TOTALS','CONTRACT_INVARIANT_VIOLATION','facts.a_allocated_total/facts.b_allocated_total'),
    ('DISTRIBUTION_SWAP','FACT_MISMATCH','goal_effects[0].distributions.A.contribution'),
    ('DELTA_MISMATCH','FACT_MISMATCH','goal_effects[0].difference.final_wealth_delta'),
    ('INVENTED_TIME','FACT_MISMATCH','goal_effects[1].difference.months_saved_or_lost'),
    ('UNSUPPORTED_CLAIM','CLAIM_UNSUPPORTED','claims[0].future_return'),
])
def test_distribution_diagnostics_are_stable_scoped_and_never_publish_rejected_output(monkeypatch,scenario,code,field):
    def denied(*a,**k):raise AssertionError('No IO')
    monkeypatch.setattr(socket.socket,'connect',denied);monkeypatch.setattr(sqlite3,'connect',denied)
    result=service.compare_fixture(ID,scenario=scenario)
    assert result==service.compare_fixture(ID,scenario=scenario)
    index=0 if scenario=='MISSING_FIELD' else 1
    row=result['results'][index]
    assert row['validation']['status']==('UNSUPPORTED' if scenario=='UNSUPPORTED_CLAIM' else 'REJECTED')
    reason=next(d for d in row['validation']['diagnostics'] if d['code']==code and d['field']==field)
    assert reason['evidence_reference']==ID
    if scenario=='INVENTED_TIME':assert reason['expected']=='null' and reason['found']=='6'
    assert row['goal_effects']==[] and row['facts']=={} and row['explanation'] is None
    assert result['results'][1-index]['validation']['status']=='VALIDATED'
    assert result['certified_goal_effects']==service.compare_fixture(ID)['certified_goal_effects']
    assert result['differences'][0]['kind']!='FIXED_EDITORIAL_SIMULATION'


@pytest.mark.parametrize('value',[1200,1200.0,True,None,'1200','1200.000','NaN','1.2e3'])
def test_effect_money_has_no_type_or_format_coercion(value):
    fixture=service.redistribution_fixture();row=service.simulated_adapter(service.ADAPTERS[0],fixture)
    row['goal_effects'][0]['distributions']['B']['final_wealth']=value
    assert diagnose(row,adapter=service.ADAPTERS[0],fixture=fixture,allowed_explanation=fixture.explanations[0])[0]['code']=='INVALID_TYPE_FORMAT'


@pytest.mark.parametrize('mutation,code',[
    (lambda e:e.reverse(),'FACT_MISMATCH'),
    (lambda e:e[0].update(source_reference='invented-source'),'FACT_MISMATCH'),
    (lambda e:e[1]['distributions']['B'].update(achievement_date='2027-10-31'),'FACT_MISMATCH'),
    (lambda e:e[0]['difference'].update(months_saved_or_lost=None),'FACT_MISMATCH'),
    (lambda e:e[0]['distributions']['B'].update(extra='unsupported'),'UNEXPECTED_FIELD'),
    (lambda e:e.pop(),'INVALID_TYPE_FORMAT'),
])
def test_identity_source_nullable_effects_and_closed_shape(mutation,code):
    fixture=service.redistribution_fixture();row=service.simulated_adapter(service.ADAPTERS[0],fixture)
    mutation(row['goal_effects'])
    assert code in [d['code'] for d in diagnose(row,adapter=service.ADAPTERS[0],fixture=fixture,allowed_explanation=fixture.explanations[0])]


def test_changed_engine_oracle_refuses_fixture(monkeypatch):
    from backend.domains.planning.scenario_comparison import ScenarioComparisonEngine
    original=ScenarioComparisonEngine.compare
    def corrupted(self,*args,**kwargs):
        output=original(self,*args,**kwargs)
        return replace(output,entries=(output.entries[0],replace(output.entries[1],final_wealth_delta=Decimal('700.00'))))
    service.redistribution_fixture.cache_clear();monkeypatch.setattr(ScenarioComparisonEngine,'compare',corrupted)
    try:
        with pytest.raises(service.FixtureUnavailable):service.redistribution_fixture()
    finally:service.redistribution_fixture.cache_clear()


def test_frontend_effect_snapshot_matches_real_contract():
    path=Path(__file__).resolve().parents[2]/'frontend/src/app/wealth-intelligence/planning/components/redistributionComparisonFixture.json'
    snapshots=json.loads(path.read_text(encoding='utf8'))
    assert snapshots=={s:service.compare_fixture(ID,scenario=s) for s in ('VALID','DELTA_MISMATCH','INVENTED_TIME')}


def test_authenticated_closed_read_only_http_gates(monkeypatch):
    app=FastAPI();app.include_router(router,prefix='/api/v1');client=TestClient(app)
    path='/api/v1/planning/ai-lab/comparison';query={'fixture':ID}
    assert client.get(path,params=query).status_code==401
    app.dependency_overrides[get_current_user]=lambda:synthetic_scenario().principal
    monkeypatch.setattr(settings,'ENVIRONMENT','development');monkeypatch.setattr(settings,'PLANNING_COMPARISON_DEMO_ENABLED',False)
    assert client.get(path,params=query).status_code==503
    monkeypatch.setattr(settings,'PLANNING_COMPARISON_DEMO_ENABLED',True);monkeypatch.setattr(settings,'ENVIRONMENT','production')
    assert client.get(path,params=query).status_code==503
    monkeypatch.setattr(settings,'ENVIRONMENT','development')
    for scenario in service.redistribution_fixture().scenarios:
        response=client.get(path,params={**query,'scenario':scenario})
        assert response.status_code==200 and response.json()==service.compare_fixture(ID,scenario=scenario)
    for reference in (service.FIXTURE_ID,service.BUDGET_FIXTURE_ID):
        assert client.get(path,params={'fixture':reference,'scenario':'DISTRIBUTION_SWAP'}).status_code==422
    assert client.get(path,params={**query,'model':'LIVE'}).status_code==422

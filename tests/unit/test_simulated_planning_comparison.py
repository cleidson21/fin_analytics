import json
import socket
import sqlite3
from dataclasses import replace
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from backend.api.dependencies.auth import get_current_user
from backend.api.routers.planning import router
from backend.core.config import settings
from backend.integrations.ai.audit_demo import synthetic_scenario
from backend.application.services import simulated_planning_comparison as comparison


def test_same_input_deterministic_provenance_and_no_io(monkeypatch):
    comparison.certified_fixture.cache_clear()
    def denied(*a,**k): raise AssertionError('No IO allowed')
    monkeypatch.setattr(socket.socket,'connect',denied);monkeypatch.setattr(sqlite3,'connect',denied)
    original=comparison.simulated_adapter; inputs=[]
    def observed(adapter,fixture): inputs.append(fixture);return original(adapter,fixture)
    monkeypatch.setattr(comparison,'simulated_adapter',observed)
    first=comparison.compare_fixture(); second=comparison.compare_fixture()
    assert first==second and inputs[0] is inputs[1]
    assert first['results'][0]['facts']==first['results'][1]['facts']
    assert first['results'][0]['facts']['required_monthly_contribution']=='100.00'
    assert first['differences']==[dict(field='explanation',kind='FIXED_EDITORIAL_SIMULATION',offline=first['results'][0]['explanation'],online=first['results'][1]['explanation'])]
    assert all(r['source']==comparison.FIXTURE_ID and r['real_inference'] is False for r in first['results'])
    assert not {'winner','ranking','cost','latency','tokens'} & first.keys()
    first['results'][0]['facts']['target_amount']='tampered'
    assert comparison.compare_fixture()==second


@pytest.mark.parametrize('bad',['unknown','',None])
def test_unknown_reference(bad):
    with pytest.raises(comparison.FixtureUnavailable):comparison.compare_fixture(bad)


def test_arbitrary_or_altered_fixture_refused():
    fixture=comparison.certified_fixture()
    with pytest.raises(comparison.FixtureUnavailable):comparison.simulated_adapter('ONLINE_SIMULATED',replace(fixture,facts=()))
    with pytest.raises(comparison.FixtureUnavailable):comparison.simulated_adapter('LIVE',fixture)


def test_solver_oracle_failure_cannot_be_certified(monkeypatch):
    from backend.domains.planning.required_contribution_solver import RequiredContributionSolver
    original=RequiredContributionSolver.solve
    def wrong(self,*args,**kwargs):return replace(original(self,*args,**kwargs),required_monthly_contribution=__import__('decimal').Decimal('101.00'))
    comparison.certified_fixture.cache_clear()
    monkeypatch.setattr(RequiredContributionSolver,'solve',wrong)
    try:
        with pytest.raises(comparison.FixtureUnavailable):comparison.certified_fixture()
    finally:comparison.certified_fixture.cache_clear()


def test_authenticated_http_gates_errors_and_no_client_inputs(monkeypatch):
    app=FastAPI();app.include_router(router,prefix='/api/v1')
    client=TestClient(app);path='/api/v1/planning/ai-lab/comparison'
    assert client.get(path).status_code==401
    app.dependency_overrides[get_current_user]=lambda:synthetic_scenario().principal
    monkeypatch.setattr(settings,'PLANNING_COMPARISON_DEMO_ENABLED',False)
    assert client.get(path).status_code==503
    monkeypatch.setattr(settings,'PLANNING_COMPARISON_DEMO_ENABLED',True)
    monkeypatch.setattr(settings,'ENVIRONMENT','production');assert client.get(path).status_code==503
    monkeypatch.setattr(settings,'ENVIRONMENT','development')
    assert client.get(path).json()==comparison.compare_fixture()
    assert client.get(path+'?fixture_id=unknown').status_code==422
    def missing():raise comparison.FixtureUnavailable()
    monkeypatch.setattr(comparison,'compare_fixture',missing);assert client.get(path).status_code==404
    def failure():raise RuntimeError('private canary')
    monkeypatch.setattr(comparison,'compare_fixture',failure)
    assert client.get(path).json()=={'detail':{'code':'COMPARISON_UNAVAILABLE'}}

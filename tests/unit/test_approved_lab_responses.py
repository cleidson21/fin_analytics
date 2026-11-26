from datetime import datetime, timedelta, timezone
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from backend.application.services.approved_lab_responses import ApprovedLabResponses, RetrievalError
from backend.api.routers.planning import router
from backend.api.dependencies.auth import get_current_user
from backend.integrations.ai.audit_demo import synthetic_scenario
from backend.core.config import settings

def payload():
    return dict(status='APPROVED', validation='VALIDATED', model_id='models/gemini-3.5-flash-lite',
        fixture_version='synthetic.planning.fixture-v1', sources=['synthetic.planning.fixture-v1'], output={'value':'50000.00'})

def put(store, owner='one'):
    return store.put(owner,payload(),operation_id='operation',audit_reference='opaque-event')

def test_defensive_copies_latest_and_user_isolation():
    store=ApprovedLabResponses(); original=put(store)
    original['output']['value']='tampered'
    assert store.latest('one')['output']['value']=='50000.00'
    assert store.latest('one')==store.latest('one')
    with pytest.raises(RetrievalError): store.latest('two')
    with pytest.raises(RetrievalError): ApprovedLabResponses().latest('one')


def test_local_best_effort_workers_have_independent_content_and_lifetime():
    now = [datetime.now(timezone.utc)]
    worker_a = ApprovedLabResponses(clock=lambda: now[0])
    worker_b = ApprovedLabResponses(clock=lambda: now[0])
    approved = put(worker_a)
    with pytest.raises(RetrievalError) as missing:
        worker_b.latest('one')
    assert missing.value.status == 404
    assert worker_a.latest('one') == approved
    now[0] += timedelta(minutes=10)
    with pytest.raises(RetrievalError) as expired:
        worker_a.latest('one')
    assert expired.value.status == 410
    with pytest.raises(RetrievalError) as removed:
        worker_a.latest('one')
    assert removed.value.status == 404

def test_expiry_capacity_and_tampering():
    now=[datetime.now(timezone.utc)]
    store=ApprovedLabResponses(capacity=1,clock=lambda:now[0]);put(store)
    now[0]+=timedelta(minutes=10)
    with pytest.raises(RetrievalError) as error:store.latest('one')
    assert error.value.status==410
    put(store);put(store,'two')
    with pytest.raises(RetrievalError):store.latest('one')
    expires,data,mac=store._entries['two'];store._entries['two']=(expires,data+b'X',mac)
    with pytest.raises(RetrievalError) as error:store.latest('two')
    assert error.value.status==503

@pytest.mark.parametrize('field,value',[('status','REJECTED'),('validation','INVALID'),('sources',['invented']),('model_id','other')])
def test_only_approved_metadata(field,value):
    data=payload();data[field]=value
    with pytest.raises(ValueError):ApprovedLabResponses().put('one',data,operation_id='x',audit_reference='y')

def test_http_reads_without_permit_provider_or_audit(monkeypatch):
    import backend.application.services.approved_lab_responses as module
    user=synthetic_scenario().principal;store=ApprovedLabResponses();put(store,str(user.id))
    monkeypatch.setattr(module,'approved_lab_responses',store)
    monkeypatch.setattr(settings,'ENVIRONMENT','development');monkeypatch.setattr(settings,'PLANNING_GEMINI_LAB_ENABLED',True)
    app=FastAPI();app.include_router(router,prefix='/api/v1');app.dependency_overrides[get_current_user]=lambda:user
    client=TestClient(app);path='/api/v1/planning/ai-lab/gemini-explanation/latest'
    from dataclasses import replace
    from uuid import UUID
    app.dependency_overrides[get_current_user]=lambda:replace(user,id=UUID('22222222-2222-4222-8222-222222222222'))
    assert client.get(path).status_code==404
    app.dependency_overrides[get_current_user]=lambda:user
    assert client.get(path).status_code==200
    assert client.get(path).json()==client.get(path).json()
    monkeypatch.setattr(settings,'ENVIRONMENT','production');assert client.get(path).status_code==503
    monkeypatch.setattr(settings,'ENVIRONMENT','development');monkeypatch.setattr(settings,'PLANNING_GEMINI_LAB_ENABLED',False)
    assert client.get(path).status_code==503
    app.dependency_overrides.clear();assert client.get(path).status_code==401


def test_planning_lab_status_reports_independent_gates_without_initializing_provider(monkeypatch):
    from backend.api.dependencies import planning_gemini_lab

    def unexpected(*args):
        pytest.fail("A read of the gates must not initialize Gemini")

    monkeypatch.setattr(planning_gemini_lab, "_instance", unexpected)
    monkeypatch.setattr(settings, "ENVIRONMENT", "development")
    monkeypatch.setattr(settings, "PLANNING_GEMINI_LAB_ENABLED", False)
    monkeypatch.setattr(settings, "PLANNING_COMPARISON_DEMO_ENABLED", False)
    app = FastAPI()
    app.include_router(router, prefix="/api/v1")
    client = TestClient(app)
    base = "/api/v1/planning/ai-lab"
    assert client.get(f"{base}/status").status_code == 401
    app.dependency_overrides[get_current_user] = lambda: synthetic_scenario().principal

    response = client.get(f"{base}/status")
    assert response.status_code == 200 and response.headers["cache-control"] == "no-store"
    assert response.json() == {"gemini_enabled": False, "comparison_enabled": False}
    assert client.get(f"{base}/gemini-explanation").json()["detail"]["code"] == "LAB_DISABLED"
    assert client.get(f"{base}/comparison").json()["detail"]["code"] == "COMPARISON_DISABLED"

    monkeypatch.setattr(settings, "PLANNING_COMPARISON_DEMO_ENABLED", True)
    assert client.get(f"{base}/status").json() == {"gemini_enabled": False, "comparison_enabled": True}
    monkeypatch.setattr(settings, "ENVIRONMENT", "production")
    assert client.get(f"{base}/status").json() == {"gemini_enabled": False, "comparison_enabled": False}

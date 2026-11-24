from dataclasses import replace
from datetime import date
from decimal import Decimal
from uuid import UUID
from types import SimpleNamespace

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.application.services.goal_budget_context import GoalBudgetContextService
from backend.application.services.smart_context_consumer_foundation import SmartContextConsumerFoundation
from backend.application.services.smart_financial_context_service import SmartFinancialContextService
from backend.domains.smart_context import (
    SmartValue, SmartValueKey, SmartValueType, SmartValueOwner, SmartValueSource,
    SmartSemanticType, SmartDefaultState, SmartOverridePolicy, SmartValueScope,
    SmartFreshness, SmartUnavailableReason, SmartFeatureContext, SmartContextFeature,
)
from backend.api.routers.planning import router
from backend.api.dependencies.auth import get_current_user
from backend.api.dependencies.planning import require_disposable_budget_context, get_goal_budget_context_service, require_certified_budget_context, get_budget_read_only_session, get_budget_current_user
from backend.database.session import get_db
from backend.integrations.ai.audit_demo import synthetic_scenario

TODAY = date(2026,11,9)
DAY = date(2026,10,12)
USER = UUID(int=1)


def reference(**changes):
    value=SmartValue(key=SmartValueKey.HEALTH_SAVINGS_AMOUNT,value=Decimal('150.00'),
        value_type=SmartValueType.MONEY,semantic_type=SmartSemanticType.DERIVED,
        owner=SmartValueOwner.FINANCIAL_HEALTH,source=SmartValueSource.FINANCIAL_HEALTH,
        source_label='Synthetic Health',state=SmartDefaultState.SUGGESTED_REFERENCE,
        override_policy=SmartOverridePolicy.USE_AS_REFERENCE,
        scope=SmartValueScope('CONSOLIDATED_HEALTH'),reference_period='2026-10',
        freshness=SmartFreshness.CLOSED_PERIOD)
    return replace(value,**changes)


class Source:
    def __init__(self,values):self.values=values;self.calls=[]
    def get_context_for(self,db,user_id,*,feature,as_of_date):
        self.calls.append((db,user_id,feature,as_of_date))
        return SmartFeatureContext(feature,as_of_date,tuple(self.values))


def service(values):
    source=Source(values)
    return GoalBudgetContextService(SmartContextConsumerFoundation(source),clock=lambda:TODAY),source


def test_closed_reference_uses_goal_foundation_and_minimizes_output():
    other=replace(reference(),key=SmartValueKey.GOAL_CURRENT_AMOUNT,value=Decimal('999.00'))
    consumer,source=service([reference(),other])
    result=consumer.read('db',USER,DAY)
    assert source.calls==[('db',USER,SmartContextFeature.GOAL,date(2026,10,31))]
    assert result.value=='150.00' and result.eligible and result.ineligibility_reason is None
    assert result.reference_period=='2026-10' and result.as_of_date==DAY
    assert result.source_as_of_date==date(2026,10,31)
    assert '999' not in result.model_dump_json()
    assert result.source=='FINANCIAL_HEALTH' and result.semantic_type=='DERIVED'


@pytest.mark.parametrize('changes,reason',[
    ({'freshness':SmartFreshness.PARTIAL_PERIOD},'PERIOD_OPEN'),
    ({'freshness':None},'PERIOD_OPEN'),
    ({'freshness':SmartFreshness.STALE_EVIDENCE},'STALE_EVIDENCE'),
    ({'source':SmartValueSource.USER_PROFILE},'INVALID_PROVENANCE'),
    ({'scope':SmartValueScope('OTHER')},'INVALID_PROVENANCE'),
    ({'reference_period':'2026-09'},'PERIOD_MISMATCH'),
    ({'value':Decimal('-1.00')},'INVALID_AMOUNT'),
])
def test_ineligibility_is_server_side(changes,reason):
    consumer,_=service([reference(**changes)])
    result=consumer.read(None,USER,DAY)
    assert not result.eligible and result.ineligibility_reason==reason


def test_zero_is_available_and_copyable():
    consumer,_=service([reference(value=Decimal('0.00'))])
    result=consumer.read(None,USER,DAY)
    assert result.eligible and result.value=='0.00'


def test_missing_and_unavailable_reference_are_explicit_null():
    for values in ([],[reference(value=None,state=SmartDefaultState.INCOMPLETE_OR_UNAVAILABLE,
            unavailable_reason=SmartUnavailableReason.SOURCE_UNAVAILABLE)]):
        consumer,_=service(values);result=consumer.read(None,USER,DAY)
        assert result.value is None and not result.eligible
        assert result.ineligibility_reason==('REFERENCE_ABSENT' if not values else 'SOURCE_UNAVAILABLE')


def test_calendar_month_alone_never_confers_eligibility():
    consumer,_=service([reference(reference_period='2026-11')])
    assert not consumer.read(None,USER,TODAY).eligible
    consumer,source=service([reference()])
    with pytest.raises(ValueError):consumer.read(None,USER,date(2026,12,1))
    assert source.calls==[]


def test_real_composer_refuses_ownership_before_every_source():
    from backend.application.exceptions.smart_context_ownership_error import SmartContextOwnershipUnavailableError
    class Guard:
        def resolve(self,db,user):raise SmartContextOwnershipUnavailableError('safe')
    class DeniedSource:
        def read_owned(self,*args):pytest.fail('Financial read before ownership')
        def read_month(self,*args,**kwargs):pytest.fail('Financial read before ownership')
    composer=SmartFinancialContextService(ownership_guard=Guard(),goal_source=DeniedSource(),health_source=DeniedSource())
    consumer=GoalBudgetContextService(SmartContextConsumerFoundation(composer),clock=lambda:TODAY)
    for user in (UUID(int=1),UUID(int=2)):
        with pytest.raises(SmartContextOwnershipUnavailableError):consumer.read(None,user,DAY)


def test_read_only_api_and_errors(monkeypatch):
    app=FastAPI();app.include_router(router,prefix='/api/v1')
    app.dependency_overrides[require_disposable_budget_context]=lambda:None
    app.dependency_overrides[get_db]=lambda:object()
    class FakeReadSession:
        async def run_sync(self, callback):return callback(object())
    app.dependency_overrides[require_certified_budget_context]=FakeReadSession
    app.dependency_overrides[get_budget_read_only_session]=lambda:object()
    client=TestClient(app,client=('127.0.0.1',50000));path='/api/v1/planning/goals/budget-context'
    assert client.get(path,params={'as_of_date':DAY.isoformat()}).status_code==401
    app.dependency_overrides[get_budget_current_user]=lambda:synthetic_scenario().principal
    consumer,source=service([reference()])
    app.dependency_overrides[get_goal_budget_context_service]=lambda:consumer
    for user in (UUID(int=1),UUID(int=2)):
        app.dependency_overrides[get_budget_current_user]=lambda:replace(synthetic_scenario().principal,id=user)
        assert client.get(path,params={'as_of_date':DAY.isoformat()}).json()['value']=='150.00'
        assert source.calls[-1][1]==user
    assert client.get(path,params={'as_of_date':DAY.isoformat(),'user_id':'other'}).status_code==422
    assert client.get(path,params={'as_of_date':'bad'}).status_code==422
    assert client.post(path,json={}).status_code==405
    from backend.application.exceptions.smart_context_ownership_error import SmartContextOwnershipUnavailableError
    def deny(*args):raise SmartContextOwnershipUnavailableError('private detail')
    monkeypatch.setattr(consumer,'read',deny)
    response=client.get(path,params={'as_of_date':DAY.isoformat()})
    assert response.status_code==403 and 'private detail' not in response.text
    def fail(*args):raise RuntimeError('private failure')
    monkeypatch.setattr(consumer,'read',fail)
    assert client.get(path,params={'as_of_date':DAY.isoformat()}).status_code==503


def test_operational_database_and_production_are_disabled_before_sessions(monkeypatch):
    from backend.core.config import settings
    from backend.database import disposable
    from fastapi import HTTPException
    monkeypatch.setattr(settings,'ENVIRONMENT','production')
    with pytest.raises(HTTPException) as error:require_disposable_budget_context()
    assert error.value.status_code==503
    app=FastAPI();app.include_router(router,prefix='/api/v1')
    def no_session():pytest.fail('Disabled endpoint must not open auth or data sessions')
    app.dependency_overrides[get_current_user]=no_session
    app.dependency_overrides[get_db]=no_session
    assert TestClient(app,client=('127.0.0.1',50000)).get('/api/v1/planning/goals/budget-context',params={'as_of_date':DAY.isoformat()}).status_code==503
    monkeypatch.setattr(settings,'ENVIRONMENT','development')
    def deny(*args,**kwargs):raise RuntimeError('Operational path denied')
    monkeypatch.setattr(disposable,'require_disposable_sqlite_url',deny)
    with pytest.raises(HTTPException):require_disposable_budget_context()


def test_real_single_user_guard_accepts_owner_and_refuses_other_before_sources():
    from sqlalchemy import create_engine
    from sqlalchemy.orm import Session
    from datetime import datetime
    from backend.infrastructure.persistence.models.user import UserModel
    from backend.domain.enums.user_role import UserRole
    from backend.application.exceptions.smart_context_ownership_error import SmartContextOwnershipUnavailableError
    from backend.domains.health.service import HistoricalFinancialMetricsService
    from backend.application.dtos.cashflow_summary_dto import MonthlyCashflowPeriodDTO
    engine=create_engine('sqlite:///:memory:')
    UserModel.__table__.create(engine)
    calls=[]
    class Goals:
        def read_owned(self,db,user):calls.append('goals');return ()
    class Health:
        def read_month(self,db,*,as_of_date,current_user_id=None):
            calls.append('health')
            return HistoricalFinancialMetricsService().build([
                MonthlyCashflowPeriodDTO('2026-10',Decimal('1000.00'),Decimal('850.00'))])[0]
    try:
        with Session(engine) as db:
            db.add(UserModel(id=USER,email='synthetic@example.test',name='Synthetic',
                hashed_password='unused-test-only',role=UserRole.VIEWER,is_active=True,
                is_verified=True,created_at=datetime(2026,1,1)))
            db.commit()
            foundation=SmartContextConsumerFoundation(SmartFinancialContextService(goal_source=Goals(),health_source=Health()))
            consumer=GoalBudgetContextService(foundation,clock=lambda:TODAY)
            assert consumer.read(db,USER,DAY).value=='150.00'
            assert calls==['goals','health']
            calls.clear()
            with pytest.raises(SmartContextOwnershipUnavailableError):consumer.read(db,UUID(int=2),DAY)
            assert calls==[]
    finally:
        engine.dispose()


def test_wrong_purpose_and_ambiguous_context_are_refused():
    consumer,_=service([reference(),reference()])
    with pytest.raises(ValueError):consumer.read(None,USER,DAY)
    foundation=SimpleNamespace(get_goal_context=lambda *args,**kw:SmartFeatureContext(SmartContextFeature.PLANNING,kw['as_of_date'],()))
    with pytest.raises(ValueError):GoalBudgetContextService(foundation,clock=lambda:TODAY).read(None,USER,DAY)

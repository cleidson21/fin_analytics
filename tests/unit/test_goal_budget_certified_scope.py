"""Real certificate/JWT/GOAL/Health path, exclusively on disposable SQLite."""
import json
import socket
import sqlite3
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from types import SimpleNamespace
from uuid import UUID, uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.orm import sessionmaker

from backend.api.dependencies.database import get_db_session
from backend.api.routers.planning import router
from backend.application.services import local_ledger_scope as scope
from backend.application.services.smart_context_consumer_foundation import SmartContextConsumerFoundation
from backend.application.services.smart_context_sources import HealthSmartContextSource, GoalSmartContextSource
from backend.core.config import settings
from backend.database.session import get_db
from backend.domain.enums.user_role import UserRole
from backend.domains.pierre.models import Account, LegacyBase, Transaction
from backend.infrastructure.persistence.models.user import UserModel
from backend.infrastructure.persistence.models.goal import GoalModel
from backend.infrastructure.security.jwt_service import JWTService
from scripts.certify_local_ledger import envelope, issue_certificate, reviewed_inventory

OWNER = UUID(int=9101)
PATH = '/api/v1/planning/goals/budget-context?as_of_date=2026-10-28'


@pytest.fixture
def certified_context(tmp_path, monkeypatch):
    path = tmp_path / 'synthetic-health.sqlite'
    engine = create_engine(f'sqlite:///{path.as_posix()}', connect_args={'check_same_thread': False})
    LegacyBase.metadata.create_all(engine)
    UserModel.__table__.create(engine)
    GoalModel.__table__.create(engine)
    sessions = sessionmaker(engine)
    with sessions() as db:
        db.add(UserModel(id=OWNER, email='synthetic@example.test', name='Synthetic',
            hashed_password='unused-test-only', role=UserRole.VIEWER, is_active=True,
            is_verified=True, created_at=datetime(2026, 1, 1)))
        db.add(Account(provider='pierre', external_id='synthetic-account', name='Synthetic', type='BANK'))
        db.flush()
        for key, amount, classification in [('income', '1000.00', 'ENTRADA'), ('expense', '850.00', 'SAIDA')]:
            db.add(Transaction(provider='pierre', external_id=key, account_provider='pierre',
                account_external_id='synthetic-account', description='Synthetic fixture',
                amount=Decimal(amount), currency='BRL', date=datetime(2026, 10, 12),
                status='POSTED', type='CREDIT', governance_status='CLASSIFIED',
                economic_classification=classification, manual_transaction=False))
        db.commit()
    marker = tmp_path / 'installation.json'
    marker.write_text(json.dumps({'installation_id': str(uuid4()), 'generation': str(uuid4())}))
    certificate = tmp_path / 'certificate.json'
    for key, value in dict(JWT_SECRET='synthetic-certificate-test-secret', PIERRE_API_KEY='synthetic-only',
        ENVIRONMENT='development', LOCAL_LEDGER_ENABLED=True, PLANNING_HEALTH_READ_ONLY_ENABLED=True,
        LOCAL_LEDGER_INSTALLATION_FILE=str(marker), LOCAL_LEDGER_CERTIFICATE_FILE=str(certificate)).items():
        monkeypatch.setattr(settings, key, value)
    with sessions() as db:
        review = reviewed_inventory(db)
        review['connection_evidence'] = 'Explicit synthetic connection review'
        review['account_confirmations'] = [{**account, 'evidence': 'Explicit synthetic ownership'}
            for account in review['inventory']['accounts']]
        cert = issue_certificate(db, review, days=1, capabilities={scope.HEALTH_GOAL_BUDGET_READ})

    def save(value=cert):
        certificate.write_text(json.dumps(envelope(value)), encoding='utf8')
    save()
    async_engine = create_async_engine(f'sqlite+aiosqlite:///{path.as_posix()}')
    async_sessions = async_sessionmaker(async_engine)
    async def auth_session():
        async with async_sessions() as db:
            yield db
            await db.commit()
    def data_session():
        with sessions() as db:
            yield db
    app = FastAPI()
    app.include_router(router, prefix='/api/v1')
    from backend.api.routers.auth import router as auth_router
    app.include_router(auth_router, prefix='/api/v1')
    app.dependency_overrides[get_db_session] = auth_session
    app.dependency_overrides[get_db] = data_session
    from backend.database import engine as engine_module
    monkeypatch.setattr(engine_module, 'engine', engine)
    calls = []
    for cls, method, label in [(SmartContextConsumerFoundation, 'get_goal_context', 'GOAL'),
                              (GoalSmartContextSource, 'read_owned', 'goals'),
                              (HealthSmartContextSource, 'read_month', 'health')]:
        original = getattr(cls, method)
        def track(self, *args, _original=original, _label=label, **kwargs):
            calls.append(_label)
            assert args[0].connection().connection.driver_connection.in_transaction
            return _original(self, *args, **kwargs)
        monkeypatch.setattr(cls, method, track)
    monkeypatch.setattr(socket, 'create_connection', lambda *a, **kw: pytest.fail('Network forbidden'))
    def snapshot():
        with sqlite3.connect(f'file:{path.as_posix()}?mode=ro', uri=True) as db:
            return tuple(db.iterdump())
    token = JWTService(settings.JWT_SECRET, 60, 7).create_access_token(OWNER)
    with TestClient(app, client=('127.0.0.1',50000)) as client:
        class FixtureState(SimpleNamespace):
            def __repr__(self):
                return 'SyntheticHealthScopeFixture'
        yield FixtureState(client=client, headers={'Authorization': f'Bearer {token}'},
            cert=cert, save=save, path=path, certificate=certificate, marker=marker,
            sessions=sessions, calls=calls, snapshot=snapshot, review=review, app=app)
        client.portal.call(async_engine.dispose)
    engine.dispose()


@pytest.mark.parametrize('case', ['missing', 'expired', 'signature', 'revoked', 'other-user',
    'other-database', 'installation', 'generation', 'connection', 'generic-read', 'unknown',
    'mixed-unknown', 'disabled', 'wrong-identity', 'second-user', 'unknown-account'])
def test_certification_denies_before_context_and_sources(certified_context, monkeypatch, case):
    fixture = certified_context
    changes = {
        'expired': {'expires_at': datetime.now(timezone.utc) - timedelta(seconds=1)},
        'revoked': {'revoked': True}, 'other-user': {'user_id': uuid4()},
        'other-database': {'database_identity': 'different-synthetic-database'},
        'installation': {'installation_id': uuid4()}, 'generation': {'generation': uuid4()},
        'generic-read': {'capabilities': frozenset({'read'})},
        'unknown': {'capabilities': frozenset({'health.unknown'})},
        'mixed-unknown': {'capabilities': frozenset({scope.HEALTH_GOAL_BUDGET_READ, 'health.unknown'})},
    }
    if case in changes:
        fixture.save(fixture.cert.model_copy(update=changes[case]))
    elif case == 'missing':
        fixture.certificate.unlink()
    elif case == 'signature':
        data = json.loads(fixture.certificate.read_text())
        data['signature'] = 'invalid-synthetic-signature'
        fixture.certificate.write_text(json.dumps(data))
    elif case == 'disabled':
        monkeypatch.setattr(settings, 'LOCAL_LEDGER_ENABLED', False)
    elif case == 'connection':
        monkeypatch.setattr(settings, 'PIERRE_API_KEY', 'different-synthetic-key')
    elif case == 'wrong-identity':
        with fixture.sessions() as db:
            stored = db.get(UserModel, OWNER)
            stored.id = UUID(int=9102)
            db.commit()
        token = JWTService(settings.JWT_SECRET, 60, 7).create_access_token(UUID(int=9102))
        fixture.headers = {'Authorization': f'Bearer {token}'}
    elif case == 'unknown-account':
        with fixture.sessions() as db:
            db.add(Account(provider='pierre', external_id='unreviewed', name='Synthetic', type='BANK'))
            db.commit()
    elif case == 'second-user':
        with fixture.sessions() as db:
            db.add(UserModel(id=UUID(int=9102), email='second@example.test', name='Synthetic two',
                hashed_password='unused', role=UserRole.VIEWER, is_active=True, is_verified=True,
                created_at=datetime(2026,1,1)))
            db.commit()
    before = fixture.snapshot()
    response = fixture.client.get(PATH, headers=fixture.headers)
    assert response.status_code == 403
    assert response.json() == {'detail': {'code': 'BUDGET_CONTEXT_FORBIDDEN'}}
    assert fixture.calls == []
    assert fixture.snapshot() == before


@pytest.mark.parametrize('mode', ['positive', 'zero', 'unavailable'])
def test_authorized_real_health_read_is_minimal_and_read_only(certified_context, mode):
    fixture = certified_context
    if mode != 'positive':
        with fixture.sessions() as db:
            expense = db.get(Transaction, ('pierre', 'expense'))
            if mode == 'zero':
                expense.amount = Decimal('1000.00')
            else:
                for transaction in db.query(Transaction):
                    transaction.economic_classification = 'IGNORAR'
            db.commit()
    before = fixture.snapshot()
    response = fixture.client.get(PATH, headers=fixture.headers)
    assert response.status_code == 200, response.text
    result = response.json()
    assert fixture.calls == ['GOAL', 'goals', 'health']
    assert result['value'] == {'positive': '150.00', 'zero': '0.00', 'unavailable': None}[mode]
    assert result['eligible'] is (mode != 'unavailable')
    assert result['reference_type'] == 'HEALTH_SAVINGS_AMOUNT'
    assert result['source'] == 'FINANCIAL_HEALTH' and result['reference_period'] == '2026-10'
    assert 'certificate' not in response.text and 'synthetic-account' not in response.text
    assert fixture.snapshot() == before


def test_authentication_precedes_context(certified_context):
    assert certified_context.client.get(PATH).status_code == 401
    assert certified_context.calls == []


def test_issuer_rejects_unknown_capability_and_generic_read_stays_separate(certified_context):
    with certified_context.sessions() as db:
        with pytest.raises(ValueError):
            issue_certificate(db, certified_context.review, days=1,
                capabilities={scope.HEALTH_GOAL_BUDGET_READ, 'health.unknown'})
        old = issue_certificate(db, certified_context.review, days=1, capabilities={'read'})
        assert old.capabilities == frozenset({'read'})
        with pytest.raises(scope.LedgerScopeDenied):
            scope.resolve_scope(db, OWNER, 'read')


def test_explicit_combination_grants_only_the_named_capabilities(certified_context):
    with certified_context.sessions() as db:
        combined = issue_certificate(db, certified_context.review, days=1,
            capabilities={'read', scope.HEALTH_GOAL_BUDGET_READ})
    certified_context.save(combined)
    assert certified_context.client.get(PATH, headers=certified_context.headers).status_code == 200
    with certified_context.sessions() as db:
        with pytest.raises(scope.LedgerScopeDenied):
            scope.resolve_scope(db, OWNER, 'import')


def test_health_capability_cannot_be_issued_in_production(certified_context, monkeypatch):
    monkeypatch.setattr(settings, 'ENVIRONMENT', 'production')
    with certified_context.sessions() as db:
        with pytest.raises(ValueError):
            issue_certificate(db, certified_context.review, days=1,
                capabilities={scope.HEALTH_GOAL_BUDGET_READ})


def test_health_extension_cannot_open_private_certificate_for_non_disposable_database(monkeypatch):
    from backend.database import disposable
    def deny(*args, **kwargs):
        raise RuntimeError('Synthetic unsupported destination')
    monkeypatch.setattr(disposable, 'require_disposable_sqlite_url', deny)
    monkeypatch.setattr(settings, 'ENVIRONMENT', 'development')
    monkeypatch.setattr(settings, 'LOCAL_LEDGER_ENABLED', True)
    monkeypatch.setattr(scope, 'read_certificate', lambda: pytest.fail('Private certificate access forbidden'))
    fake_db = SimpleNamespace(get_bind=lambda: SimpleNamespace(url='unused'))
    with pytest.raises(scope.LedgerScopeDenied):
        scope.resolve_scope(fake_db, OWNER, scope.HEALTH_GOAL_BUDGET_READ)
    with pytest.raises(RuntimeError):
        issue_certificate(fake_db, {}, days=1, capabilities={scope.HEALTH_GOAL_BUDGET_READ})

"""Real application with a certified disposable synthetic ledger and Health reads.

Run from repo root with PYTHONPATH set to the repository. Provider execution and
external connections are denied. The optional mode file controls test failures.
"""
import asyncio
import json
from datetime import datetime
from decimal import Decimal
import os
import sqlite3
from pathlib import Path
import sys
import threading
import time
from uuid import UUID, uuid4

import uvicorn

run_server = uvicorn.run


def isolated_server(app, **options):
    from backend.application.services.smart_context_sources import HealthSmartContextSource
    from backend.application.dtos.cashflow_summary_dto import MonthlyCashflowPeriodDTO
    from backend.domains.health.service import HistoricalFinancialMetricsService
    from backend.database.session import SessionLocal
    from backend.infrastructure.persistence.models.goal import GoalModel
    from backend.domain.enums.goal_type import GoalType
    from backend.domain.enums.goal_status import GoalStatus
    from backend.integrations.ai.fake_provider import DeterministicFakeAIProvider
    from backend.integrations.ai.gemini_provider import GeminiAIProvider
    from backend.core.config import settings
    from backend.database.engine import engine
    from backend.domains.pierre.models import Account, LegacyBase, Transaction
    from backend.application.services.local_ledger_scope import HEALTH_GOAL_BUDGET_READ
    from scripts.certify_local_ledger import envelope, issue_certificate, reviewed_inventory

    LegacyBase.metadata.create_all(engine)
    with SessionLocal() as session:
        session.add(GoalModel(id=UUID(int=1), user_id=UUID('11111111-1111-4111-8111-111111111111'),
            name='Meta sintética de demonstração', goal_type=GoalType.WEALTH_TARGET,
            status=GoalStatus.ACTIVE, target_amount=Decimal('1200.00'), current_amount=Decimal('0.00'),
            created_at=datetime(2026,1,1), updated_at=datetime(2026,10,28)))
        session.add(Account(provider='pierre', external_id='synthetic-account', name='Synthetic', type='BANK'))
        session.flush()
        for month in (9, 10, 11):
            for key, amount, classification in [('income', '1000.00', 'ENTRADA'), ('expense', '850.00', 'SAIDA')]:
                session.add(Transaction(provider='pierre', external_id=f'{key}-{month}',
                    account_provider='pierre', account_external_id='synthetic-account',
                    description='Synthetic fixture', amount=Decimal(amount), currency='BRL',
                    date=datetime(2026,month,1), status='POSTED', type='CREDIT',
                    governance_status='CLASSIFIED', economic_classification=classification,
                    manual_transaction=False))
        session.commit()

    # The existing harness has already allocated and enforced this disposable root.
    private = Path(engine.url.database).parent
    settings.LOCAL_LEDGER_INSTALLATION_FILE = str(private / 'installation.json')
    settings.LOCAL_LEDGER_CERTIFICATE_FILE = str(private / 'pierre-certificate.json')
    settings.LOCAL_LEDGER_HEALTH_CERTIFICATE_FILE = str(private / 'health-certificate.json')
    settings.LOCAL_LEDGER_ENABLED = True
    settings.PLANNING_HEALTH_READ_ONLY_ENABLED = True
    settings.PIERRE_API_KEY = 'synthetic-connection-only'
    Path(settings.LOCAL_LEDGER_INSTALLATION_FILE).write_text(json.dumps({
        'installation_id':str(uuid4()), 'generation':str(uuid4())}), encoding='utf8')
    with SessionLocal() as session:
        review = reviewed_inventory(session)
        review['connection_evidence'] = 'Synthetic test connection explicitly authorized'
        review['account_confirmations'] = [{**account, 'evidence':'Synthetic test account explicitly authorized'}
            for account in review['inventory']['accounts']]
        certificate = issue_certificate(session, review, days=1, capabilities={HEALTH_GOAL_BUDGET_READ})
        insufficient = issue_certificate(session, review, days=1, capabilities={'read'})
        pierre_certificate = issue_certificate(session, review, days=1,
            capabilities={'read', 'import', 'governance.write', 'history'})
    Path(settings.LOCAL_LEDGER_CERTIFICATE_FILE).write_text(json.dumps(envelope(pierre_certificate)),encoding='utf8')
    certificate_path = Path(settings.LOCAL_LEDGER_HEALTH_CERTIFICATE_FILE)
    certificate_path.write_text(json.dumps(envelope(certificate)), encoding='utf8')
    original_read = HealthSmartContextSource.read_month

    def read_synthetic_month(self, db, *, as_of_date, current_user_id=None):
        mode_file = os.environ.get('HEALTH_CONTEXT_TEST_MODE_FILE')
        mode = Path(mode_file).read_text(encoding='utf8').strip() if mode_file and Path(mode_file).exists() else 'ready'
        if mode == 'missing':
            return None
        if mode == 'error':
            raise RuntimeError('Controlled synthetic source failure')
        if mode not in {'zero', 'invalid-amount'}:
            return original_read(self, db, as_of_date=as_of_date, current_user_id=current_user_id)
        return HistoricalFinancialMetricsService().build([
            MonthlyCashflowPeriodDTO(as_of_date.strftime('%Y-%m'), Decimal('1000.00'),
                                    Decimal('1200.00') if mode == 'invalid-amount' else Decimal('1000.00'))
        ])[0]

    HealthSmartContextSource.read_month = read_synthetic_month

    async def deny_generation(*args, **kwargs):
        raise AssertionError('Provider execution is forbidden in this demonstration')

    DeterministicFakeAIProvider.generate = deny_generation
    GeminiAIProvider.generate = deny_generation

    def allow_loopback_only(event, arguments):
        if event == 'socket.connect' and isinstance(arguments[1], tuple):
            if arguments[1][0] not in ('127.0.0.1', '::1'):
                raise AssertionError('External connections are forbidden')

    sys.addaudithook(allow_loopback_only)

    last_control_mode = None
    visual = os.environ.get('HEALTH_CONTEXT_VISUAL_TRANSPORT') == 'true'
    dedicated = None
    http_counts = {'GET': 0, 'HEAD': 0, 'POST': 0}

    @app.middleware('http')
    async def controlled_latency(request, call_next):
        nonlocal last_control_mode
        if (visual and request.app is dedicated and request.url.path in {
                '/api/v1/planning/goals/budget-context', '/api/v1/planning/goals/budget-context/session'}):
            # Count requests before guards, including denied GETs. Never log
            # Authorization, request bodies, identity, dates or financial data.
            http_counts[request.method] = http_counts.get(request.method, 0) + 1
            counts_file = os.environ.get('HEALTH_CONTEXT_HTTP_COUNTS_FILE')
            if counts_file:
                destination = Path(counts_file)
                temporary = destination.with_suffix('.tmp')
                temporary.write_text(json.dumps(http_counts), encoding='utf8')
                temporary.replace(destination)
        control = os.environ.get('HEALTH_CONTEXT_CERTIFICATE_MODE_FILE')
        mode = Path(control).read_text(encoding='utf8').strip() if control and Path(control).exists() else 'valid'
        settings.PLANNING_HEALTH_READ_ONLY_ENABLED = mode != 'disabled'
        session_app = dedicated if visual else app
        if visual or os.environ.get('HEALTH_CONTEXT_OPERATIONAL_SESSION') == 'true':
            # Private disposable control only. Never available in the operator app.
            from backend.application.services.health_operational_session import HealthOperationalSession
            if mode == 'disabled':
                session_app.state.health_operational_session.close()
            elif mode == 'new-session' and last_control_mode != mode:
                session_app.state.health_operational_session.close()
                certificate_path.write_text(json.dumps(envelope(certificate)), encoding='utf8')
                session_app.state.health_operational_session = HealthOperationalSession.authorize(
                    engine.url, operator_authorized=True)
            elif mode == 'short' and last_control_mode != mode:
                from datetime import timedelta, timezone
                session_app.state.health_operational_session.expires_at = datetime.now(timezone.utc) + timedelta(seconds=8)
                session_app.state.health_operational_session.monotonic_deadline = time.monotonic() + 8
            last_control_mode = mode
        if (request.url.path == '/api/v1/auth/login'
                and os.environ.get('HEALTH_CONTEXT_READ_ONLY_LOGIN') == 'true'
                and mode != 'conventional'):
            # Test-only transport routing. Authentication, password verification,
            # scoped JWT issuance and certificate checks use the real endpoint.
            request.scope['path'] = '/api/v1/planning/goals/budget-context/session'
            request.scope['raw_path'] = request.scope['path'].encode()
        if request.url.path == '/api/v1/auth/login' and mode == 'other-user':
            from backend.infrastructure.persistence.models.user import UserModel
            with SessionLocal() as session:
                other_id = UUID('22222222-2222-4222-8222-222222222222')
                if session.get(UserModel, other_id) is None:
                    owner = session.get(UserModel, UUID('11111111-1111-4111-8111-111111111111'))
                    session.add(UserModel(id=other_id, email='planning-demo-other@example.test',
                        name='Second synthetic identity', hashed_password=owner.hashed_password,
                        role=owner.role, is_active=True, is_verified=True,
                        created_at=datetime(2026,1,1)))
                    session.commit()
        if request.url.path.endswith('/goals/budget-context'):
            # Private test control only. No HTTP endpoint for certificate changes.
            if mode == 'missing':
                certificate_path.unlink(missing_ok=True)
            else:
                selected = insufficient if mode == 'insufficient' else certificate
                certificate_path.write_text(json.dumps(envelope(selected)), encoding='utf8')
            await asyncio.sleep(0.4)
        return await call_next(request)

    # Keep a synthetic writer connection alive so WAL/SHM remain present. It
    # writes setup only; HTTP authentication and Health use the real RO reader.
    writer = None
    if os.environ.get('HEALTH_CONTEXT_WAL') == 'true':
        writer = sqlite3.connect(engine.url.database)
        assert writer.execute('PRAGMA journal_mode=WAL').fetchone()[0] == 'wal'
        writer.execute('PRAGMA wal_autocheckpoint=0')
        writer.execute("UPDATE users SET name='Planning Demo WAL'")
        writer.commit()
        print('DISPOSABLE HEALTH WAL BACKEND; EXISTING WAL/SHM; NO LIVE', flush=True)
    options["port"] = 8083
    if os.environ.get('HEALTH_CONTEXT_OPERATIONAL_SESSION') == 'true':
        from backend.application.services.health_operational_session import HealthOperationalSession
        settings.LOCAL_LEDGER_HEALTH_ISSUANCE_ENABLED = False
        app.state.health_operational_session = HealthOperationalSession.authorize(
            engine.url, operator_authorized=True)
    dedicated_server = None
    dedicated_thread = None
    if visual:
        from backend.api.health_read_only import create_health_session_app
        settings.LOCAL_LEDGER_HEALTH_ISSUANCE_ENABLED = False
        dedicated = create_health_session_app(operator_authorized=True)
        dedicated.middleware('http')(controlled_latency)
        dedicated_server = uvicorn.Server(uvicorn.Config(dedicated, host='127.0.0.1', port=8084,
            log_level='warning', access_log=False))
        dedicated_thread = threading.Thread(target=dedicated_server.run, daemon=True)
        dedicated_thread.start()
    try:
        return run_server(app, **options)
    finally:
        if dedicated_server is not None:
            dedicated_server.should_exit = True
            dedicated_thread.join(timeout=10)
            dedicated.state.health_operational_session.close()
        if os.environ.get('HEALTH_CONTEXT_OPERATIONAL_SESSION') == 'true':
            app.state.health_operational_session.close()
        if writer is not None:
            writer.close()


if __name__ == '__main__':
    uvicorn.run = isolated_server
    sys.argv = ['goal-budget-context-demo']
    from backend.integrations.ai.planning_explanation_ui_demo import main
    main()

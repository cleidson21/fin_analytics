"""Real application on disposable auth/Goal data, with a synthetic Health boundary.

Run from repo root with PYTHONPATH set to the repository. Provider execution and
external connections are denied. The optional mode file controls test failures.
"""
import asyncio
from datetime import datetime
from decimal import Decimal
import os
from pathlib import Path
import sys
from uuid import UUID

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

    with SessionLocal() as session:
        session.add(GoalModel(id=UUID(int=1), user_id=UUID('11111111-1111-4111-8111-111111111111'),
            name='Meta sintética de demonstração', goal_type=GoalType.WEALTH_TARGET,
            status=GoalStatus.ACTIVE, target_amount=Decimal('1200.00'), current_amount=Decimal('0.00'),
            created_at=datetime(2026,1,1), updated_at=datetime(2026,10,28)))
        session.commit()

    def read_synthetic_month(self, db, *, as_of_date):
        mode_file = os.environ.get('HEALTH_CONTEXT_TEST_MODE_FILE')
        mode = Path(mode_file).read_text(encoding='utf8').strip() if mode_file and Path(mode_file).exists() else 'ready'
        if mode == 'missing':
            return None
        if mode == 'error':
            raise RuntimeError('Controlled synthetic source failure')
        expense = Decimal('1000.00') if mode == 'zero' else Decimal('850.00')
        return HistoricalFinancialMetricsService().build([
            MonthlyCashflowPeriodDTO(as_of_date.strftime('%Y-%m'), Decimal('1000.00'), expense)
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

    @app.middleware('http')
    async def controlled_latency(request, call_next):
        if request.url.path.endswith('/goals/budget-context'):
            await asyncio.sleep(0.4)
        return await call_next(request)

    options["port"] = 8083
    return run_server(app, **options)


if __name__ == '__main__':
    uvicorn.run = isolated_server
    sys.argv = ['goal-budget-context-demo']
    from backend.integrations.ai.planning_explanation_ui_demo import main
    main()

"""Focused governance regressions on disposable SQLite, without real ledgers."""
from datetime import datetime
from decimal import Decimal
from uuid import uuid4
import json

import pytest
from sqlalchemy import create_engine
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.orm import Session

from backend.application.use_cases.governance import GetGovernanceImportsUseCase
from backend.domain.enums.provider_type import ProviderType
from backend.domains.pierre.models import Account, GovernanceAuditLog, LegacyBase, Transaction
from backend.domains.pierre.repository import GovernanceRepository, TransactionRepository
from backend.infrastructure.persistence.models.sync_log import SyncLogModel, SyncStatus


def test_classification_rollback_restores_pending_snapshot_and_no_op_has_no_event():
    engine = create_engine("sqlite:///:memory:")
    LegacyBase.metadata.create_all(engine)
    try:
        with Session(engine) as db:
            db.add(Account(provider="pierre", external_id="synthetic", name="Synthetic", type="BANK"))
            db.add(Transaction(provider="pierre", external_id="event", account_provider="pierre",
                               account_external_id="synthetic", description="Synthetic",
                               amount=Decimal("1.00"), currency="BRL", date=datetime(2026, 1, 1),
                               status="POSTED", type="DEBIT", governance_status="PENDING"))
            db.commit()
            repo = TransactionRepository()
            repo.classify(db, "pierre", "event", "SAIDA", changed_by="owner")
            db.flush()
            event_id = db.query(GovernanceAuditLog.id).scalar()
            repo.classify(db, "pierre", "event", "SAIDA", changed_by="owner")
            db.flush()
            assert db.query(GovernanceAuditLog).count() == 1
            GovernanceRepository().rollback_to_event(db, "pierre", "event", event_id,
                                                     changed_by="owner")
            db.flush()
            tx = db.get(Transaction, ("pierre", "event"))
            assert tx.governance_status == "PENDING" and tx.governed_at is None
            events = db.query(GovernanceAuditLog).order_by(GovernanceAuditLog.id).all()
            assert json.loads(events[-1].before_json) == json.loads(events[0].after_json)
            assert json.loads(events[-1].after_json) == json.loads(events[0].before_json)
    finally:
        engine.dispose()


@pytest.mark.asyncio
async def test_import_list_uses_source_filename_and_never_calls_staging_an_insert():
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as connection:
        await connection.run_sync(SyncLogModel.__table__.create)
    owner = uuid4()
    try:
        async with async_sessionmaker(engine)() as session:
            session.add(SyncLogModel(id="synthetic-run", user_id=str(owner),
                                     provider=ProviderType.MYPROFIT_EVOLUCAO,
                                     status=SyncStatus.RUNNING, transactions_synced=2,
                                     provider_metadata={"filename": "private\\evolution.csv",
                                                        "parse_report": {"total_rows": 3, "valid_rows": 2,
                                                                         "invalid_rows": 1},
                                                        "staging_rows": [{"synthetic": True}] * 2}))
            await session.commit()
            result = await GetGovernanceImportsUseCase(session).execute(owner, limit=1, offset=0)
            item = result["items"][0]
            assert result["total"] == 1 and result["offset"] == 0
            assert item["file_name"] == "evolution.csv"
            assert item["rows_read"] == 3 and item["rows_failed"] == 1
            assert item["rows_inserted"] is None and item["rows_updated"] is None
            session.add_all([
                SyncLogModel(id="synthetic-ativos", user_id=owner.hex,
                    provider=ProviderType.MYPROFIT_ATIVOS, status=SyncStatus.SUCCESS,
                    provider_metadata={"filename": "sensitive/Ativos.csv"}),
                SyncLogModel(id="synthetic-pierre", user_id=str(owner),
                    provider=ProviderType.PIERRE, status=SyncStatus.SUCCESS,
                    provider_metadata={"filename": "secret/ledger.csv"}),
                SyncLogModel(id="other-owner", user_id=str(uuid4()),
                    provider=ProviderType.MYPROFIT_ATIVOS, status=SyncStatus.SUCCESS,
                    provider_metadata={"filename": "Ativos.csv"}),
            ])
            await session.commit()
            use_case = GetGovernanceImportsUseCase(session)
            filtered = await use_case.execute(owner, limit=1, offset=0,
                status=SyncStatus.SUCCESS, q="ATIVOS", source_domain="MYPROFIT")
            assert filtered["total"] == 1 and filtered["items"][0]["id"] == "synthetic-ativos"
            assert filtered["items"][0]["file_name"] == "Ativos.csv"
            assert (await use_case.execute(owner, q="sensitive", source_domain="MYPROFIT"))["total"] == 0
            assert (await use_case.execute(owner, q="PIERRE", source_domain="PIERRE"))["total"] == 1
            assert (await use_case.execute(owner, status=SyncStatus.SUCCESS, limit=1,
                    offset=1))["total"] == 2
    finally:
        await engine.dispose()

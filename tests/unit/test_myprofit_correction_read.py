"""D5 impact inventory on disposable SQLite; no financial correction is enabled."""
from datetime import date, datetime, timezone
from decimal import Decimal
from uuid import uuid4

import pytest
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from backend.application.services.myprofit_correction_read import read_myprofit_correction_impact
from backend.domain.enums.provider_type import ProviderType
from backend.infrastructure.persistence.models.sync_log import SyncLogModel, SyncStatus
from backend.infrastructure.persistence.models.wealth.income_event import IncomeEventModel


@pytest.mark.asyncio
async def test_d5_impact_counts_only_owned_account_facts_and_its_evidence_links():
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as connection:
        await connection.run_sync(SyncLogModel.__table__.create)
        await connection.run_sync(IncomeEventModel.__table__.create)
    owner, other_owner = str(uuid4()), str(uuid4())
    account, other_account = str(uuid4()), str(uuid4())
    now = datetime(2026, 12, 14, tzinfo=timezone.utc)
    try:
        async with async_sessionmaker(engine, expire_on_commit=False)() as session:
            runs = [
                SyncLogModel(id="source", user_id=owner, provider=ProviderType.MYPROFIT_PROVENTOS,
                    status=SyncStatus.SUCCESS, provider_metadata={"confirmed_account_id": account}),
                SyncLogModel(id="linked", user_id=owner, provider=ProviderType.MYPROFIT_PROVENTOS,
                    status=SyncStatus.PARTIAL, provider_metadata={"confirmed_account_id": account,
                        "evidence_links": [{"record_id": "fact", "previous_run_id": "source"}]}),
                SyncLogModel(id="other-owner", user_id=other_owner,
                    provider=ProviderType.MYPROFIT_PROVENTOS, status=SyncStatus.SUCCESS,
                    provider_metadata={"confirmed_account_id": account,
                        "evidence_links": [{"record_id": "fact", "previous_run_id": "source"}]}),
                SyncLogModel(id="other-account", user_id=owner,
                    provider=ProviderType.MYPROFIT_PROVENTOS, status=SyncStatus.SUCCESS,
                    provider_metadata={"confirmed_account_id": other_account,
                        "evidence_links": [{"record_id": "fact", "previous_run_id": "source"}]}),
            ]
            session.add_all(runs)
            session.add(IncomeEventModel(id="fact", account_id=account, asset_id=str(uuid4()),
                event_type="DIVIDENDO", payment_date=date(2026, 11, 1), ex_date=None,
                quantity=Decimal("1"), value_per_unit=Decimal("2"),
                gross_amount=Decimal("2"), run_id="source", source_type="MYPROFIT_PROVENTOS",
                created_at=now, updated_at=now))
            await session.commit()
            source = await session.get(SyncLogModel, "source")
            impact = await read_myprofit_correction_impact(session, source)
            assert impact["direct_fact_count"] == 1
            assert impact["linked_existing_fact_count"] == 0
            assert impact["dependent_run_ids"] == ["linked"]
            assert impact["financial_correction_enabled"] is False
            linked = await read_myprofit_correction_impact(session, runs[1])
            assert linked["direct_fact_count"] == 0
            assert linked["linked_existing_fact_count"] == 1
            assert (await session.scalar(select(func.count()).select_from(IncomeEventModel))) == 1
    finally:
        await engine.dispose()


@pytest.mark.asyncio
async def test_d5_impact_preserves_unknown_account_as_unknown():
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as connection:
        await connection.run_sync(SyncLogModel.__table__.create)
    try:
        async with async_sessionmaker(engine, expire_on_commit=False)() as session:
            run = SyncLogModel(id="legacy", user_id=str(uuid4()),
                provider=ProviderType.MYPROFIT_ATIVOS, status=SyncStatus.RUNNING,
                provider_metadata={"source_sha256": "synthetic"})
            session.add(run)
            await session.commit()
            impact = await read_myprofit_correction_impact(session, run)
            assert impact["direct_fact_count"] is None
            assert impact["linked_existing_fact_count"] is None
            assert impact["reversibility"] == "NOT_ESTABLISHED"
    finally:
        await engine.dispose()

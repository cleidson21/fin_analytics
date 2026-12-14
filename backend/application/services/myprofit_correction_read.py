"""Bounded, read-only D5 impact inventory; no correction authority."""
from __future__ import annotations

import json
from uuid import UUID

from sqlalchemy import func, select

from backend.domain.enums.provider_type import ProviderType
from backend.infrastructure.persistence.models.sync_log import SyncLogModel, SyncStatus
from backend.infrastructure.persistence.models.wealth.income_event import IncomeEventModel
from backend.infrastructure.persistence.models.wealth.position_snapshot import PositionSnapshotModel


async def read_myprofit_correction_impact(session, log: SyncLogModel) -> dict | None:
    if log.provider not in {ProviderType.MYPROFIT_ATIVOS, ProviderType.MYPROFIT_PROVENTOS}:
        return None
    metadata = log.provider_metadata if isinstance(log.provider_metadata, dict) else {}
    account = metadata.get("confirmed_account_id")
    model = (PositionSnapshotModel if log.provider == ProviderType.MYPROFIT_ATIVOS
             else IncomeEventModel)
    direct = (await session.execute(select(func.count()).select_from(model).where(
        model.run_id == log.id, model.account_id == account))).scalar_one() if account else None
    links = metadata.get("evidence_links") or []
    linked_ids = {item.get("record_id") for item in links
                  if isinstance(item, dict) and isinstance(item.get("record_id"), str)}
    linked = ((await session.execute(select(func.count()).select_from(model).where(
        model.id.in_(linked_ids), model.account_id == account))).scalar_one()
        if linked_ids and account else (0 if account else None))
    owner = UUID(str(log.user_id))
    other_links = (await session.execute(select(
        SyncLogModel.id, func.json_extract(SyncLogModel.provider_metadata, "$.evidence_links")
    ).where(func.lower(SyncLogModel.user_id).in_((str(owner), owner.hex)),
            SyncLogModel.provider == log.provider, SyncLogModel.id != log.id,
            func.json_extract(SyncLogModel.provider_metadata,
                              "$.confirmed_account_id") == account))).all() if account else []
    dependent_ids = []
    for run_id, raw_links in other_links:
        try:
            parsed = json.loads(raw_links) if isinstance(raw_links, str) else raw_links
        except (TypeError, ValueError):
            parsed = None
        if isinstance(parsed, list) and any(isinstance(item, dict)
                and item.get("previous_run_id") == log.id for item in parsed):
            dependent_ids.append(run_id)
    return {"state": "POLICY_PENDING_D5", "source_type": log.provider.value,
            "confirmed_account_id": account,
            "direct_fact_count": direct,
            "linked_existing_fact_count": linked,
            "dependent_run_ids": sorted(dependent_ids),
            "identity_state": "SOURCE_AND_FACT_MATCH_REQUIRES_REVIEW",
            "fact_identity_contract": (
                "ACCOUNT_ASSET_REFERENCE_DATE; CUSTODY_NOT_IN_FACT_IDENTITY"
                if log.provider == ProviderType.MYPROFIT_ATIVOS else
                "ACCOUNT_ASSET_TYPE_PAYMENT_EX_DATE_AMOUNT; NULL_EX_DATE_AND_AMOUNT_CHANGE_NEED_REVIEW"),
            "reversibility": "NOT_ESTABLISHED",
            "affected_read_models": (["INCOME_REALIZED", "INCOME_COVERAGE"]
                                     if log.provider == ProviderType.MYPROFIT_PROVENTOS else
                                     ["OBSERVED_COMPOSITION", "POSITION_DETAIL"]),
            "financial_correction_enabled": False,
            "run_confirmed": log.status in {SyncStatus.SUCCESS, SyncStatus.PARTIAL}}

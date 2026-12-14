"""Point-in-time evidence inventory for 10.5-B; never certifies position values."""
from __future__ import annotations

from datetime import date
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session, defer

from backend.application.exceptions.planning_portfolio_source_error import (
    PlanningPortfolioSourceAmbiguousError, PlanningPortfolioSourceError,
    PlanningPortfolioSourceInconsistentError, PortfolioSourceFailure,
)
from backend.application.services.planning_portfolio_source_resolver import PlanningPortfolioSourceResolver, PortfolioTemporalMode
from backend.domain.enums.provider_type import ProviderType
from backend.infrastructure.persistence.models.sync_log import SyncLogModel, SyncStatus
from backend.infrastructure.persistence.models.wealth.position_snapshot import PositionSnapshotModel


def read_portfolio_readiness(db: Session, owner_id: UUID, as_of: date) -> dict:
    """Expose only authorized aggregate and structural position evidence.

    The existing ADR-023 resolver owns tenant/scope/run validation. A snapshot
    value or user-declared reference date alone never becomes certified 10.5-B.
    """
    try:
        facts = PlanningPortfolioSourceResolver(
            temporal_mode=PortfolioTemporalMode.LATEST_KNOWN_FOR_MONTH).history(db, owner_id, as_of)
    except PlanningPortfolioSourceError as error:
        if error.reason == PortfolioSourceFailure.FORBIDDEN:
            raise
        code = ("MULTIPLE_PORTFOLIO_SCOPES" if isinstance(error, PlanningPortfolioSourceAmbiguousError)
                else "AGGREGATE_PROVENANCE_INVALID" if isinstance(error, PlanningPortfolioSourceInconsistentError)
                else "NO_ELIGIBLE_AGGREGATE")
        return {"state": "BLOCKED", "aggregate_observation": None,
                "positions": None, "certified_position_total_brl": None,
                "certified_composition_available": False, "reasons": [code]}
    if not facts:
        return {"state": "BLOCKED", "aggregate_observation": None,
                "positions": None, "certified_position_total_brl": None,
                "certified_composition_available": False, "reasons": ["NO_ELIGIBLE_AGGREGATE"]}

    fact = facts[-1]
    scope = fact.provenance.account_id
    aggregate = {"value_brl": format(fact.amount, "f"),
                 "reference_month": fact.as_of.reference_month,
                 "source": fact.provenance.source_type,
                 "run_id": fact.provenance.run_id,
                 "known_at": fact.provenance.updated_at.isoformat(),
                 "temporal_mode": PortfolioTemporalMode.LATEST_KNOWN_FOR_MONTH.value,
                 "scope": scope,
                 "temporal_granularity": "MONTH"}
    all_rows = tuple(db.execute(select(PositionSnapshotModel).where(
        PositionSnapshotModel.account_id == scope,
    )).scalars())
    run_ids = {row.run_id for row in all_rows if row.run_id}
    runs = {run.id: run for run in db.execute(select(SyncLogModel).options(
        defer(SyncLogModel.provider_metadata)).where(
        SyncLogModel.id.in_(run_ids))).scalars()}
    for row in all_rows:
        try:
            date.fromisoformat(row.reference_date)
        except (TypeError, ValueError):
            return {"state": "BLOCKED", "aggregate_observation": aggregate,
                    "positions": None, "certified_position_total_brl": None,
                    "certified_composition_available": False, "reasons": ["POSITION_DATE_INVALID"]}
        run = runs.get(row.run_id)
        try:
            run_owner = UUID(str(run.user_id)) if run is not None else None
        except (TypeError, ValueError):
            run_owner = None
        if (row.source_type != ProviderType.MYPROFIT_ATIVOS.value or run is None
                or run.provider != ProviderType.MYPROFIT_ATIVOS or run.status != SyncStatus.SUCCESS
                or run_owner != owner_id):
            return {"state": "BLOCKED", "aggregate_observation": aggregate,
                    "positions": None, "certified_position_total_brl": None,
                    "certified_composition_available": False, "reasons": ["POSITION_PROVENANCE_INVALID"]}
    rows = [row for row in all_rows if row.reference_date <= as_of.isoformat()]
    if not rows:
        return {"state": "EVIDENCE_REQUIRED", "aggregate_observation": aggregate,
                "positions": {"snapshot_count": 0, "value_present_count": 0,
                              "declared_reference_date": None, "coverage": "NO_POSITIONS"},
                "certified_position_total_brl": None,
                "certified_composition_available": False, "reasons": ["NO_POSITION_OBSERVATIONS"]}

    latest_date = max(row.reference_date for row in rows)
    latest = [row for row in rows if row.reference_date == latest_date]
    present = sum(row.current_value is not None for row in latest)
    reasons = ["SOURCE_EFFECTIVE_DATE_NOT_CERTIFIED", "CUSTODY_NOT_CERTIFIED",
               "NATIVE_AND_PRESENTATION_CURRENCY_NOT_RECONCILED",
               "POSITION_VALUE_SEMANTICS_NOT_CERTIFIED", "UNIVERSE_NOT_RECONCILED"]
    if present < len(latest):
        reasons.insert(0, "POSITION_VALUES_MISSING")
    if latest_date[:7] != fact.as_of.reference_month:
        reasons.insert(0, "AGGREGATE_POSITION_PERIOD_MISMATCH")
    return {"state": "EVIDENCE_REQUIRED", "aggregate_observation": aggregate,
            "positions": {"snapshot_count": len(latest), "value_present_count": present,
                          "declared_reference_date": latest_date,
                          "coverage": "PARTIAL_EVIDENCE_NOT_CERTIFIED"},
            "certified_position_total_brl": None,
            "certified_composition_available": False, "reasons": reasons}

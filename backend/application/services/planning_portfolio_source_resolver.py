"""ADR-023 single-tenant portfolio-source resolver.

This application service reads persisted facts only.  It deliberately has no
HTTP concerns and does not alter Planning engine mathematics.
"""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
import json
from enum import Enum
from typing import Iterable
from uuid import UUID

from sqlalchemy import select, text
from sqlalchemy.orm import Session, defer

from backend.application.exceptions.planning_portfolio_source_error import (
    PortfolioSourceFailure,
    PlanningPortfolioSourceAmbiguousError,
    PlanningPortfolioSourceInconsistentError,
    PlanningPortfolioSourceUnavailableError,
)
from backend.domain.enums.provider_type import ProviderType
from backend.domains.planning.facts import InitialWealthFact
from backend.domains.planning.readers import PlanningPortfolioReadQuery
from backend.infrastructure.persistence.models.sync_log import SyncLogModel, SyncStatus
from backend.infrastructure.persistence.models.user import UserModel
from backend.infrastructure.persistence.models.wealth.portfolio_snapshot import (
    PortfolioSnapshotModel,
)
from backend.infrastructure.persistence.models.wealth.portfolio_evolution_revision import PortfolioEvolutionRevisionModel
from backend.infrastructure.persistence.models.wealth.evolution_regularization import PortfolioEvolutionBaselineRowModel
from backend.application.services.myprofit_import_assessment import EVOLUTION_FIELDS


class PortfolioTemporalMode(str, Enum):
    AS_OF_STRICT = "AS_OF_STRICT"
    LATEST_KNOWN_FOR_MONTH = "LATEST_KNOWN_FOR_MONTH"


class PlanningPortfolioSourceResolver:
    """Resolve exactly one authorized MyProfit portfolio fact for an as-of date."""

    _SOURCE_TYPE = ProviderType.MYPROFIT_EVOLUCAO.value

    def __init__(self, reader: PlanningPortfolioReadQuery | None = None,
                 temporal_mode: PortfolioTemporalMode = PortfolioTemporalMode.AS_OF_STRICT) -> None:
        self._reader = reader or PlanningPortfolioReadQuery()
        self._temporal_mode = temporal_mode

    def resolve(
        self,
        db: Session,
        current_user_id: UUID,
        as_of_date: date,
    ) -> InitialWealthFact:
        eligible = self._eligible(db, current_user_id, as_of_date)
        if not eligible:
            raise PlanningPortfolioSourceUnavailableError(
                "No eligible investment portfolio snapshot is available for as_of_date.",
                reason=PortfolioSourceFailure.NO_ELIGIBLE_AS_OF,
            )
        return self._reader.initial_wealth_from_snapshot(eligible[-1])

    def history(
        self, db: Session, current_user_id: UUID, as_of_date: date,
    ) -> tuple[InitialWealthFact, ...]:
        """Return the same admitted current versions in monthly order."""
        return tuple(
            self._reader.initial_wealth_from_snapshot(row)
            for row in self._eligible(db, current_user_id, as_of_date)
        )

    def _eligible(
        self, db: Session, current_user_id: UUID, as_of_date: date,
    ) -> tuple[PortfolioSnapshotModel, ...]:
        current_user = self._as_uuid(current_user_id, "current_user_id")
        self._require_single_tenant_user(db, current_user)

        snapshots = tuple(
            db.execute(
                select(PortfolioSnapshotModel).order_by(
                    PortfolioSnapshotModel.account_id.asc(),
                    PortfolioSnapshotModel.reference_month.asc(),
                )
            ).scalars()
        )
        candidate_scopes = tuple(
            sorted(
                {
                    snapshot.account_id
                    for snapshot in snapshots
                    if snapshot.source_type == self._SOURCE_TYPE
                }
            )
        )
        if not candidate_scopes:
            raise PlanningPortfolioSourceUnavailableError(
                "No eligible investment portfolio scope is available.",
                reason=PortfolioSourceFailure.NO_DATA,
            )

        runs = self._runs_by_id(db, snapshots)
        scopes = []
        for scope in candidate_scopes:
            scope_snapshots = tuple(
                snapshot
                for snapshot in snapshots
                if snapshot.account_id == scope
            )
            self._validate_scope(scope_snapshots, runs, current_user)
            scopes.append(scope)

        if len(scopes) > 1:
            raise PlanningPortfolioSourceAmbiguousError(
                "More than one eligible investment portfolio scope exists."
            )

        eligible = []
        for snapshot in snapshots:
            if snapshot.account_id != scopes[0]:
                continue
            if self._is_eligible_as_of(snapshot, as_of_date):
                eligible.append(snapshot)
            elif (self._temporal_mode == PortfolioTemporalMode.AS_OF_STRICT
                  and self._reference_month_key(snapshot.reference_month) <=
                  (as_of_date.year, as_of_date.month)):
                previous = self._previous_version_as_of(db, snapshot, as_of_date, current_user)
                if previous is not None:
                    eligible.append(previous)
        return tuple(eligible)

    def _previous_version_as_of(self, db: Session, active: PortfolioSnapshotModel,
                                as_of_date: date, owner: UUID) -> PortfolioSnapshotModel | None:
        if db.execute(text("SELECT 1 FROM sqlite_master WHERE type='table' "
                           "AND name='portfolio_evolution_revisions'")).first() is None:
            return None
        revisions = db.execute(select(PortfolioEvolutionRevisionModel).where(
            PortfolioEvolutionRevisionModel.owner_id == owner,
            PortfolioEvolutionRevisionModel.account_id == active.account_id,
            PortfolioEvolutionRevisionModel.reference_month == active.reference_month,
        ).order_by(PortfolioEvolutionRevisionModel.known_at,
                   PortfolioEvolutionRevisionModel.revision)).scalars().all()
        baselines = []
        if db.execute(text("SELECT 1 FROM sqlite_master WHERE type='table' "
                           "AND name='portfolio_evolution_baseline_rows'")).first() is not None:
            baselines = db.execute(select(PortfolioEvolutionBaselineRowModel).where(
                PortfolioEvolutionBaselineRowModel.owner_id == owner,
                PortfolioEvolutionBaselineRowModel.account_id == active.account_id,
                PortfolioEvolutionBaselineRowModel.reference_month == active.reference_month,
            )).scalars().all()
        try:
            future = [row for row in (*revisions, *baselines)
                      if date.fromisoformat(row.known_at[:10]) > as_of_date
                      and (not hasattr(row, "decision") or row.decision == "ADMIT_SOURCE")]
            future.sort(key=lambda row: (row.known_at, row.id))
        except (TypeError, ValueError) as error:
            raise PlanningPortfolioSourceInconsistentError(
                "Historical revision timestamp is malformed.") from error
        if not future:
            return None
        before = json.loads(future[0].before_json)
        try:
            known = datetime.fromisoformat(before["updated_at"])
            if known.date() > as_of_date:
                return None
            previous_run = db.get(SyncLogModel, before["run_id"])
            if (previous_run is None or previous_run.provider != ProviderType.MYPROFIT_EVOLUCAO
                    or previous_run.status != SyncStatus.SUCCESS
                    or self._as_uuid(previous_run.user_id, "revision_run_user_id") != owner):
                raise PlanningPortfolioSourceInconsistentError("Historical revision provenance is not owned.")
            values = {field: Decimal(before[field]) if before[field] is not None else None
                      for field in EVOLUTION_FIELDS}
            return PortfolioSnapshotModel(account_id=active.account_id,
                reference_month=active.reference_month, run_id=before["run_id"],
                source_type=self._SOURCE_TYPE, updated_at=known, **values)
        except (KeyError, TypeError, ValueError, ArithmeticError) as error:
            raise PlanningPortfolioSourceInconsistentError("Historical revision evidence is malformed.") from error

    @staticmethod
    def _as_uuid(value: object, field_name: str) -> UUID:
        try:
            return value if isinstance(value, UUID) else UUID(str(value))
        except (TypeError, ValueError, AttributeError) as error:
            raise PlanningPortfolioSourceInconsistentError(
                f"{field_name} is not a valid UUID."
            ) from error

    def _require_single_tenant_user(self, db: Session, current_user: UUID) -> None:
        users = tuple(db.execute(select(UserModel.id)).scalars())
        if len(users) != 1:
            raise PlanningPortfolioSourceUnavailableError(
                "The single-tenant portfolio invariant is not satisfied.",
                reason=PortfolioSourceFailure.FORBIDDEN,
            )
        if self._as_uuid(users[0], "stored_user_id") != current_user:
            raise PlanningPortfolioSourceUnavailableError(
                "The authenticated user does not own the canonical portfolio tenant.",
                reason=PortfolioSourceFailure.FORBIDDEN,
            )

    @staticmethod
    def _runs_by_id(
        db: Session,
        snapshots: Iterable[PortfolioSnapshotModel],
    ) -> dict[str, SyncLogModel]:
        run_ids = sorted(
            {
                snapshot.run_id
                for snapshot in snapshots
                if snapshot.run_id is not None and snapshot.run_id.strip()
            }
        )
        if not run_ids:
            return {}
        runs = db.execute(
            select(SyncLogModel).options(defer(SyncLogModel.provider_metadata)).where(
                SyncLogModel.id.in_(run_ids))
        ).scalars()
        return {run.id: run for run in runs}

    def _validate_scope(
        self,
        snapshots: Iterable[PortfolioSnapshotModel],
        runs: dict[str, SyncLogModel],
        current_user: UUID,
    ) -> None:
        for snapshot in snapshots:
            self._reference_month_key(snapshot.reference_month)
            if snapshot.source_type != self._SOURCE_TYPE:
                raise PlanningPortfolioSourceInconsistentError(
                    "Portfolio scope contains an incompatible source type."
                )
            if snapshot.run_id is None or not snapshot.run_id.strip():
                raise PlanningPortfolioSourceInconsistentError(
                    "Portfolio scope contains a snapshot without run provenance."
                )
            run = runs.get(snapshot.run_id)
            if run is None:
                raise PlanningPortfolioSourceInconsistentError(
                    "Portfolio scope contains an unknown sync run."
                )
            provider = run.provider.value if hasattr(run.provider, "value") else str(run.provider)
            status = run.status.value if hasattr(run.status, "value") else str(run.status)
            if provider != self._SOURCE_TYPE or status != SyncStatus.SUCCESS.value:
                raise PlanningPortfolioSourceInconsistentError(
                    "Portfolio scope contains a non-successful or incompatible sync run."
                )
            if self._as_uuid(run.user_id, "sync_run_user_id") != current_user:
                raise PlanningPortfolioSourceInconsistentError(
                    "Portfolio scope contains a sync run owned by another user.",
                    reason=PortfolioSourceFailure.FORBIDDEN,
                )

    @staticmethod
    def _reference_month_key(reference_month: object) -> tuple[int, int]:
        if not isinstance(reference_month, str):
            raise PlanningPortfolioSourceInconsistentError(
                "Portfolio reference_month must use YYYY-MM."
            )
        try:
            parsed = datetime.strptime(reference_month, "%Y-%m")
        except ValueError as error:
            raise PlanningPortfolioSourceInconsistentError(
                "Portfolio reference_month must use YYYY-MM."
            ) from error
        if parsed.strftime("%Y-%m") != reference_month:
            raise PlanningPortfolioSourceInconsistentError(
                "Portfolio reference_month must use YYYY-MM."
            )
        return parsed.year, parsed.month

    def _is_eligible_as_of(
        self,
        snapshot: PortfolioSnapshotModel,
        as_of_date: date,
    ) -> bool:
        reference_year, reference_month = self._reference_month_key(snapshot.reference_month)
        if (reference_year, reference_month) > (as_of_date.year, as_of_date.month):
            return False
        if not isinstance(snapshot.updated_at, datetime):
            raise PlanningPortfolioSourceInconsistentError(
                "Portfolio snapshot_version_updated_at is required."
            )
        return (self._temporal_mode == PortfolioTemporalMode.LATEST_KNOWN_FOR_MONTH
                or snapshot.updated_at.date() <= as_of_date)

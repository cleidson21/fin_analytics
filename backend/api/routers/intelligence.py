"""Owner-scoped deterministic intelligence and persistent on-demand briefings.

Authorization follows the exact financial domain(s) accessed:
- Banking-only queries require Pierre authorization.
- Wealth-only queries require Wealth authorization (wealth.read/wealth.write when enabled).
- Hybrid queries require BOTH domains.
- Persisted briefings re-check live domain authorization on every read so revocation
  or expiration cannot be bypassed via stored snapshots.
"""
from __future__ import annotations

from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field

from backend.api.dependencies.auth import get_current_user
from backend.application.dtos.user_response_dto import UserResponseDTO
from backend.application.services.deterministic_intelligence import (
    BRIEFING_TYPES,
    INTENTS,
    answer_intent,
    render_briefing,
)
from backend.application.services.deterministic_intelligence_orchestrator import (
    pending_myprofit_imports as _pending_myprofit_imports,
    read_intelligence_snapshot,
)
from backend.application.services.intelligence_authorization import (
    ALL_DOMAINS,
    DOMAIN_BANKING,
    DOMAIN_WEALTH,
    IntelligenceSessionContext,
    domains_for_briefing_kind,
    domains_for_intent,
    domains_for_persisted_run,
    require_intelligence_session,
)
from backend.application.services.persistent_briefing_runs import (
    BriefingRunError,
    PersistentBriefingRunsService,
)

router = APIRouter(prefix="/intelligence", tags=["Deterministic Intelligence"])

__all__ = ["router", "_pending_myprofit_imports"]


class BriefingRunRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kind: str = Field(min_length=1, max_length=24)
    month: str | None = Field(default=None, min_length=7, max_length=7)
    idempotency_key: str | None = Field(default=None, min_length=1, max_length=128)
    force_refresh: bool = False


class BriefingRunRecoverRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    acknowledge_abandonment: bool = False
    reason: str = Field(min_length=5, max_length=240)


@router.get("/insights")
def intelligence_insights(
    month: str | None = Query(default=None),
    domain: Literal["ALL", "BANKING", "WEALTH"] = Query(default="ALL"),
    current_user: UserResponseDTO = Depends(get_current_user),
    ctx: IntelligenceSessionContext = Depends(require_intelligence_session),
):
    required = (
        frozenset({DOMAIN_BANKING})
        if domain == "BANKING"
        else (frozenset({DOMAIN_WEALTH}) if domain == "WEALTH" else ALL_DOMAINS)
    )
    authorized = ctx.authorize(required, write=False)
    return read_intelligence_snapshot(
        month or date.today().strftime("%Y-%m"), current_user, authorized
    )


@router.post("/briefings/runs")
def execute_persistent_briefing_run(
    body: BriefingRunRequest,
    current_user: UserResponseDTO = Depends(get_current_user),
    ctx: IntelligenceSessionContext = Depends(require_intelligence_session),
):
    """Explicit on-demand deterministic briefing execution with domain-exact write authorization."""
    if body.kind not in BRIEFING_TYPES:
        raise HTTPException(422, detail={"code": "BRIEFING_TYPE_INVALID"})
    required = domains_for_briefing_kind(body.kind)
    authorized = ctx.authorize(required, write=True)
    today = date.today()
    target_month = body.month or today.strftime("%Y-%m")
    snapshot = read_intelligence_snapshot(target_month, current_user, authorized, today=today)
    service = PersistentBriefingRunsService()
    try:
        return service.execute_run(
            authorized.db,
            current_user.id,
            kind=body.kind,
            month=target_month,
            reference_date=today,
            snapshot=snapshot,
            idempotency_key=body.idempotency_key,
            force_refresh=body.force_refresh,
            begin_write=lambda: authorized.begin_write(required),
        )
    except BriefingRunError as error:
        raise HTTPException(error.status_code, detail={"code": error.code}) from None


@router.get("/briefings/runs")
def list_persistent_briefing_runs(
    kind: str | None = Query(default=None),
    month: str | None = Query(default=None),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    current_user: UserResponseDTO = Depends(get_current_user),
    ctx: IntelligenceSessionContext = Depends(require_intelligence_session),
):
    """List persisted briefing runs strictly filtered by the caller's LIVE domain certificates."""
    if kind is not None:
        if kind not in BRIEFING_TYPES:
            raise HTTPException(422, detail={"code": "BRIEFING_TYPE_INVALID"})
        ctx.authorize(domains_for_briefing_kind(kind), write=False)

    live_domains = ctx.probe_live_read_domains()
    if not live_domains:
        raise HTTPException(403, detail={"code": "INTELLIGENCE_DOMAIN_SCOPE_DENIED"})

    allowed_kinds = tuple(
        k for k in BRIEFING_TYPES if domains_for_briefing_kind(k).issubset(live_domains)
    )
    service = PersistentBriefingRunsService()
    try:
        # Filter and paginate across the ENTIRE owner universe (no 500-row cap)
        return service.list_runs(
            ctx.db,
            current_user.id,
            kind=kind,
            month=month,
            limit=limit,
            offset=offset,
            allowed_kinds=allowed_kinds,
            row_filter=lambda item: domains_for_persisted_run(item).issubset(live_domains),
        )
    except BriefingRunError as error:
        raise HTTPException(error.status_code, detail={"code": error.code}) from None


@router.get("/briefings/runs/{run_id}")
def get_persistent_briefing_run(
    run_id: str,
    current_user: UserResponseDTO = Depends(get_current_user),
    ctx: IntelligenceSessionContext = Depends(require_intelligence_session),
):
    """Read one persisted briefing run only if the caller STILL holds live certificates for its domains."""
    service = PersistentBriefingRunsService()
    try:
        detail = service.get_run_detail(ctx.db, current_user.id, run_id)
    except BriefingRunError as error:
        raise HTTPException(error.status_code, detail={"code": error.code}) from None

    required = domains_for_persisted_run(detail)
    ctx.authorize(required, write=False)
    return detail


@router.post("/briefings/runs/{run_id}/recover")
def recover_abandoned_briefing_run(
    run_id: str,
    body: BriefingRunRecoverRequest,
    current_user: UserResponseDTO = Depends(get_current_user),
    ctx: IntelligenceSessionContext = Depends(require_intelligence_session),
):
    """Explicitly and auditably recover an abandoned RUNNING briefing run after process interruption."""
    service = PersistentBriefingRunsService()
    try:
        detail = service.get_run_detail(ctx.db, current_user.id, run_id)
    except BriefingRunError as error:
        raise HTTPException(error.status_code, detail={"code": error.code}) from None

    required = domains_for_persisted_run(detail)
    authorized = ctx.authorize(required, write=True)
    try:
        return service.recover_abandoned_run(
            authorized.db,
            current_user.id,
            run_id,
            reason=body.reason,
            acknowledge_abandonment=body.acknowledge_abandonment,
            begin_write=lambda: authorized.begin_write(required),
        )
    except BriefingRunError as error:
        raise HTTPException(error.status_code, detail={"code": error.code}) from None


@router.get("/briefings/{kind}")
def intelligence_briefing(
    kind: str,
    month: str | None = Query(default=None),
    current_user: UserResponseDTO = Depends(get_current_user),
    ctx: IntelligenceSessionContext = Depends(require_intelligence_session),
):
    if kind not in BRIEFING_TYPES:
        raise HTTPException(404, detail={"code": "BRIEFING_TYPE_UNKNOWN"})
    required = domains_for_briefing_kind(kind)
    authorized = ctx.authorize(required, write=False)
    snapshot = read_intelligence_snapshot(
        month or date.today().strftime("%Y-%m"), current_user, authorized
    )
    return {
        **render_briefing(snapshot, kind),
        "persisted": False,
        "historical_mode": "RECOMPUTED_CURRENT_EVIDENCE",
    }


@router.get("/ask")
def ask_deterministic_intelligence(
    intent: str,
    month: str | None = Query(default=None),
    current_user: UserResponseDTO = Depends(get_current_user),
    ctx: IntelligenceSessionContext = Depends(require_intelligence_session),
):
    if intent not in INTENTS:
        raise HTTPException(422, detail={"code": "INTELLIGENCE_INTENT_UNKNOWN"})
    required = domains_for_intent(intent)
    authorized = ctx.authorize(required, write=False)
    snapshot = read_intelligence_snapshot(
        month or date.today().strftime("%Y-%m"), current_user, authorized
    )
    return answer_intent(snapshot, intent)

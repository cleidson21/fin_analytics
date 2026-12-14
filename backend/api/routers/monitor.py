"""Manual, owner-scoped Monitor V1. Schema probe keeps real deployment safe."""
from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from typing import Literal
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from backend.api.dependencies.auth import get_current_user
from backend.api.dependencies.wealth import require_wealth_scope
from backend.application.dtos.user_response_dto import UserResponseDTO
from backend.application.services.local_ledger_scope import CertifiedLedgerScope, LedgerScopeDenied, resolve_scope
from backend.application.services.wealth_scope import CertifiedWealthScope
from backend.application.services.market_read import read_market_series
from backend.domains.external_context import RegistryKey, resolve_series_by_key
from backend.domains.market.monitor import MonitorFact, evaluate_rule, validate_rule

router = APIRouter(prefix="/monitor", tags=["Monitor V1"])
MonitorScope = CertifiedLedgerScope | CertifiedWealthScope


def _require_budget_scope(scope: MonitorScope, user: UserResponseDTO, capability: str) -> None:
    if isinstance(scope, CertifiedWealthScope):
        try:
            resolve_scope(scope.db, user.id, capability)
        except LedgerScopeDenied:
            raise HTTPException(403, detail={"code": "MONITOR_PIERRE_SCOPE_UNAVAILABLE"}) from None


def _begin_write(scope: MonitorScope, user: UserResponseDTO, *, budget: bool) -> None:
    scope.begin_write("wealth.write" if isinstance(scope, CertifiedWealthScope) else "governance.write")
    if budget:
        try:
            _require_budget_scope(scope, user, "governance.write")
        except HTTPException:
            scope.db.rollback()
            raise


class RuleInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    kind: str
    entity_key: str = Field(min_length=1, max_length=100)
    operator: str
    threshold: str = Field(min_length=1, max_length=64)
    unit: str = Field(min_length=1, max_length=32)
    currency: str | None = Field(default=None, max_length=8)
    state: str = "ENABLED"
    expected_revision: int = Field(default=0, ge=0)


def _ready(scope: MonitorScope) -> None:
    if scope.db.execute(text("SELECT 1 FROM sqlite_master WHERE type='table' AND name='monitor_rules'"))\
            .scalar_one_or_none() is None:
        raise HTTPException(503, detail={"code": "MONITOR_SCHEMA_PENDING"})


def _validate_input(body: RuleInput) -> None:
    try:
        validate_rule(body.kind, body.operator, body.threshold, body.unit, body.currency)
    except ValueError as error:
        raise HTTPException(422, detail={"code": "MONITOR_RULE_INVALID", "reason": str(error)}) from None
    if body.state not in {"ENABLED", "DISABLED", "ARCHIVED"}:
        raise HTTPException(422, detail={"code": "MONITOR_STATE_INVALID"})
    if body.kind in {"ASSET_PRICE", "RSI14"}:
        raise HTTPException(422, detail={"code": "MONITOR_EVALUATOR_UNAVAILABLE"})
    elif body.kind == "MACRO":
        try:
            definition = resolve_series_by_key(RegistryKey(body.entity_key))
        except ValueError:
            raise HTTPException(422, detail={"code": "MONITOR_SERIES_NOT_ADMITTED"}) from None
        if body.unit != definition.unit.value:
            raise HTTPException(422, detail={"code": "MONITOR_UNIT_INVALID"})
    elif body.kind == "BUDGET_PERCENT":
        parts = body.entity_key.split("|", 2)
        if len(parts) != 3 or not re.fullmatch(r"[0-9]{4}-(0[1-9]|1[0-2])", parts[0]) or not parts[1] or not parts[2]:
            raise HTTPException(422, detail={"code": "MONITOR_BUDGET_IDENTITY_INVALID"})


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="microseconds")


def _rule(scope: MonitorScope, user: UserResponseDTO, rule_id: str):
    row = scope.db.execute(text("SELECT * FROM monitor_rules WHERE id=:id AND user_id=:owner"),
                           {"id": rule_id, "owner": user.id.hex}).mappings().first()
    if row is None:
        raise HTTPException(404, detail={"code": "MONITOR_RULE_NOT_FOUND"})
    return dict(row)


@router.get("/rules")
def list_monitor_rules(current_user: UserResponseDTO = Depends(get_current_user),
                       scope: MonitorScope = Depends(require_wealth_scope),
                       domain: Literal["ALL", "MACRO", "BUDGET"] = "ALL"):
    _ready(scope)
    if domain != "MACRO":
        _require_budget_scope(scope, current_user, "read")
    kind_filter = " AND kind='MACRO'" if domain == "MACRO" else (
        " AND kind='BUDGET_PERCENT'" if domain == "BUDGET" else "")
    rows = scope.db.execute(text("SELECT * FROM monitor_rules WHERE user_id=:owner" +
                                 kind_filter + " ORDER BY created_at DESC"),
                            {"owner": current_user.id.hex}).mappings().all()
    return {"state": "AVAILABLE", "rules": [
        {**dict(row), "evaluation_state": "UNAVAILABLE" if row["kind"] in {"ASSET_PRICE", "RSI14"}
         else "SUPPORTED"} for row in rows]}


@router.post("/rules", name="create_monitor_rule")
def create_monitor_rule(body: RuleInput, current_user: UserResponseDTO = Depends(get_current_user),
                        scope: MonitorScope = Depends(require_wealth_scope)):
    _ready(scope)
    _validate_input(body)
    if body.expected_revision != 0:
        raise HTTPException(409, detail={"code": "MONITOR_REVISION_CONFLICT"})
    if body.state == "ARCHIVED":
        raise HTTPException(422, detail={"code": "MONITOR_INITIAL_STATE_INVALID"})
    _begin_write(scope, current_user, budget=body.kind == "BUDGET_PERCENT")
    rule_id, changed = uuid4().hex, _now()
    values = {"id": rule_id, "owner": current_user.id.hex, "kind": body.kind,
              "entity": body.entity_key, "operator": body.operator, "threshold": body.threshold,
              "unit": body.unit, "currency": body.currency, "state": body.state, "revision": 1,
              "changed": changed}
    snapshot = json.dumps(values, sort_keys=True)
    try:
        scope.db.execute(text("INSERT INTO monitor_rules(id,user_id,kind,entity_key,operator,threshold,unit,currency,state,revision,created_at,updated_at) "
                              "VALUES (:id,:owner,:kind,:entity,:operator,:threshold,:unit,:currency,:state,:revision,:changed,:changed)"), values)
        scope.db.execute(text("INSERT INTO monitor_rule_events(rule_id,user_id,revision,action,snapshot_json,changed_at) "
                              "VALUES (:id,:owner,1,'CREATE',:snapshot,:changed)"), {**values, "snapshot": snapshot})
        scope.db.commit()
    except SQLAlchemyError:
        scope.db.rollback()
        raise HTTPException(503, detail={"code": "MONITOR_WRITE_UNAVAILABLE"}) from None
    return {"id": rule_id, "revision": 1}


@router.put("/rules/{rule_id}", name="update_monitor_rule")
def update_monitor_rule(rule_id: str, body: RuleInput,
                        current_user: UserResponseDTO = Depends(get_current_user),
                        scope: MonitorScope = Depends(require_wealth_scope)):
    _ready(scope)
    _validate_input(body)
    previous = _rule(scope, current_user, rule_id)
    if previous["revision"] != body.expected_revision or previous["state"] == "ARCHIVED":
        raise HTTPException(409, detail={"code": "MONITOR_REVISION_CONFLICT"})
    _begin_write(scope, current_user, budget=(body.kind == "BUDGET_PERCENT" or
                                             previous["kind"] == "BUDGET_PERCENT"))
    values = {"id": rule_id, "owner": current_user.id.hex, "kind": body.kind,
              "entity": body.entity_key, "operator": body.operator, "threshold": body.threshold,
              "unit": body.unit, "currency": body.currency, "state": body.state,
              "prior": body.expected_revision, "revision": body.expected_revision + 1, "changed": _now()}
    try:
        result = scope.db.execute(text("UPDATE monitor_rules SET kind=:kind,entity_key=:entity,operator=:operator,"
                                       "threshold=:threshold,unit=:unit,currency=:currency,state=:state,"
                                       "revision=:revision,updated_at=:changed WHERE id=:id AND user_id=:owner "
                                       "AND revision=:prior AND state!='ARCHIVED'"), values)
        if result.rowcount != 1:
            scope.db.rollback()
            raise HTTPException(409, detail={"code": "MONITOR_REVISION_CONFLICT"})
        scope.db.execute(text("INSERT INTO monitor_rule_events(rule_id,user_id,revision,action,snapshot_json,changed_at) "
                              "VALUES (:id,:owner,:revision,'UPDATE',:snapshot,:changed)"),
                         {**values, "snapshot": json.dumps(values, sort_keys=True)})
        scope.db.commit()
    except IntegrityError:
        scope.db.rollback()
        raise HTTPException(409, detail={"code": "MONITOR_REVISION_CONFLICT"}) from None
    except SQLAlchemyError:
        scope.db.rollback()
        raise HTTPException(503, detail={"code": "MONITOR_WRITE_UNAVAILABLE"}) from None
    return {"id": rule_id, "revision": values["revision"]}


def _fact(scope: MonitorScope, user: UserResponseDTO, rule: dict) -> MonitorFact:
    kind, entity = rule["kind"], rule["entity_key"]
    unavailable = MonitorFact(None, None, None, None, None, "UNAVAILABLE", None)
    if kind == "MACRO":
        model = read_market_series(scope.db, RegistryKey(entity), days=90)
        latest = model["last_known"]
        if latest is None:
            return unavailable
        state = "AVAILABLE" if model["freshness"] == "CURRENT" and model["availability"] == "AVAILABLE" else "STALE"
        return MonitorFact(latest["value"], model["unit"], None, latest["observation_date"], model["source"],
                           state, f"{model['key']}:{latest['observation_date']}:{latest['known_from']}")
    if kind == "BUDGET_PERCENT":
        from backend.api.routers.monthly_budget import monthly_budget
        month, provider, name = entity.split("|", 2)
        model = monthly_budget(month, user, scope)
        row = next((item for item in model["categories"] if item["category_provider"] == provider
                    and item["category_name"] == name), None)
        if row is None or row["used_percent"] is None:
            return unavailable
        state = "INELIGIBLE" if row["provisional"] or row["uncovered_count"] else "AVAILABLE"
        return MonitorFact(row["used_percent"], "PERCENT", None, month, "MONTHLY_BUDGET", state,
                           f"{entity}:rev{row['revision']}:spent{row['realized_brl']}")
    # No provider request is needed to conclude that price/RSI cannot produce
    # a persistent occurrence without admitted session-freshness authority.
    return MonitorFact(None, rule["unit"], rule["currency"], None, "BRAPI_FREE",
                       "INELIGIBLE", None)


@router.post("/rules/{rule_id}/evaluate", name="evaluate_monitor_rule")
def evaluate_monitor_rule(rule_id: str, current_user: UserResponseDTO = Depends(get_current_user),
                          scope: MonitorScope = Depends(require_wealth_scope)):
    _ready(scope)
    rule = _rule(scope, current_user, rule_id)
    if rule["kind"] == "BUDGET_PERCENT":
        _require_budget_scope(scope, current_user, "read")
    if rule["state"] != "ENABLED":
        return {"state": "DISABLED", "fact": None, "occurrence_id": None}
    fact = _fact(scope, current_user, rule)
    result = evaluate_rule(kind=rule["kind"], operator=rule["operator"], threshold=rule["threshold"],
                           unit=rule["unit"], currency=rule["currency"],
                           enabled=rule["state"] == "ENABLED", fact=fact)
    if result["state"] != "SATISFIED":
        return {**result, "occurrence_id": None}
    _begin_write(scope, current_user, budget=rule["kind"] == "BUDGET_PERCENT")
    # Re-read under the writer lock so a concurrent rule edit cannot produce an
    # occurrence for an obsolete revision.
    current = _rule(scope, current_user, rule_id)
    if current["revision"] != rule["revision"] or current["state"] != "ENABLED":
        scope.db.rollback()
        raise HTTPException(409, detail={"code": "MONITOR_REVISION_CONFLICT"})
    observation = result["fact"]
    values = {"id": uuid4().hex, "rule": rule_id, "owner": current_user.id.hex,
              "revision": rule["revision"], "evidence": observation["evidence_key"],
              "fact": json.dumps(observation, sort_keys=True), "changed": _now()}
    try:
        scope.db.execute(text("INSERT OR IGNORE INTO monitor_occurrences(id,rule_id,user_id,rule_revision,evidence_key,fact_json,observed_at) "
                              "VALUES (:id,:rule,:owner,:revision,:evidence,:fact,:changed)"), values)
        actual = scope.db.execute(text("SELECT id FROM monitor_occurrences WHERE rule_id=:rule AND "
                                       "rule_revision=:revision AND evidence_key=:evidence AND user_id=:owner"),
                                  values).scalar_one()
        scope.db.commit()
    except SQLAlchemyError:
        scope.db.rollback()
        raise HTTPException(503, detail={"code": "MONITOR_WRITE_UNAVAILABLE"}) from None
    return {**result, "occurrence_id": actual}


@router.get("/occurrences")
def list_monitor_occurrences(current_user: UserResponseDTO = Depends(get_current_user),
                             scope: MonitorScope = Depends(require_wealth_scope),
                             domain: Literal["ALL", "MACRO", "BUDGET"] = "ALL"):
    _ready(scope)
    if domain != "MACRO":
        _require_budget_scope(scope, current_user, "read")
    kind_filter = " AND r.kind='MACRO'" if domain == "MACRO" else (
        " AND r.kind='BUDGET_PERCENT'" if domain == "BUDGET" else "")
    rows = scope.db.execute(text("SELECT o.*,r.kind,r.entity_key FROM monitor_occurrences o "
                                 "JOIN monitor_rules r ON r.id=o.rule_id WHERE o.user_id=:owner "
                                 + kind_filter + " ORDER BY o.observed_at DESC"),
                            {"owner": current_user.id.hex}).mappings().all()
    return [{**dict(row), "fact": json.loads(row["fact_json"])} for row in rows]


@router.post("/occurrences/{occurrence_id}/ack", name="acknowledge_monitor_occurrence")
def acknowledge_monitor_occurrence(occurrence_id: str,
                                   current_user: UserResponseDTO = Depends(get_current_user),
                                   scope: MonitorScope = Depends(require_wealth_scope)):
    _ready(scope)
    kind = scope.db.execute(text("SELECT r.kind FROM monitor_occurrences o JOIN monitor_rules r "
        "ON r.id=o.rule_id WHERE o.id=:id AND o.user_id=:owner"),
        {"id": occurrence_id, "owner": current_user.id.hex}).scalar_one_or_none()
    if kind is None:
        raise HTTPException(404, detail={"code": "MONITOR_OCCURRENCE_NOT_FOUND"})
    _begin_write(scope, current_user, budget=kind == "BUDGET_PERCENT")
    current_kind = scope.db.execute(text("SELECT r.kind FROM monitor_occurrences o JOIN monitor_rules r "
        "ON r.id=o.rule_id WHERE o.id=:id AND o.user_id=:owner"),
        {"id": occurrence_id, "owner": current_user.id.hex}).scalar_one_or_none()
    if current_kind != kind:
        scope.db.rollback()
        raise HTTPException(409, detail={"code": "MONITOR_RULE_CHANGED"})
    values = {"id": occurrence_id, "owner": current_user.id.hex, "changed": _now()}
    try:
        result = scope.db.execute(text("UPDATE monitor_occurrences SET acknowledged_at=:changed WHERE id=:id "
                                       "AND user_id=:owner AND acknowledged_at IS NULL"), values)
        if result.rowcount == 1:
            scope.db.execute(text("INSERT INTO monitor_ack_events(occurrence_id,user_id,acknowledged_at) "
                                  "VALUES (:id,:owner,:changed)"), values)
        else:
            existing = scope.db.execute(text("SELECT 1 FROM monitor_occurrences WHERE id=:id AND user_id=:owner"),
                                        values).scalar_one_or_none()
            if existing is None:
                scope.db.rollback()
                raise HTTPException(404, detail={"code": "MONITOR_OCCURRENCE_NOT_FOUND"})
        scope.db.commit()
    except SQLAlchemyError:
        scope.db.rollback()
        raise HTTPException(503, detail={"code": "MONITOR_WRITE_UNAVAILABLE"}) from None
    return {"acknowledged": True}

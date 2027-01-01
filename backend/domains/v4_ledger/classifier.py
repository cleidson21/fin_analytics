"""Deterministic V4 Financial Classification Engine (V4-01.1 — P3 Hardened).

Strict separation of economic nature from consumption category:
0. Status guards:
   - `CANCELLED` -> `economic_nature='IGNORE'`, never promoted to `POSTED`/`EXPENSE`.
   - `UNKNOWN` -> `economic_nature='UNDECIDED'`, `ABSTAINED`, `needs_review=True`.
1. Explicit holder override (`USER_OVERRIDE`) — preserved across source revisions.
2. Deterministic critical economic nature guard (`REFUND`, `CARD_PAYMENT`, `TRANSFER`, `INVESTMENT`):
   runs BEFORE generic consumption rules so a merchant/description rule can NEVER turn a
   refund, card bill payment, or internal transfer into consumer expense/income!
3. Approved holder rules (`HOLDER_RULE`) — priority-ordered per `owner_id` (only applied when
   compatible with critical economic guards!).
4. Eligible local holder memory (`HOLDER_MEMORY`) — `support_count >= 2` & `conflict_count == 0`.
5. Versioned external category mapping (`EXTERNAL_CATEGORY_MAPPED`) — ONLY `EXACT` mappings.
6. Abstinence & review routing (`ABSTAINED`, `needs_review=True`).
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal
import json
import re
from typing import Any, Protocol
import unicodedata
import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.domains.v4_ledger.authorization import require_v4_owner_authorization
from backend.domains.v4_ledger.models import (
    V4AccountModel,
    V4CategoryModel,
    V4ClassificationEventModel,
    V4ClassificationRuleModel,
    V4ExternalCategoryMappingModel,
    V4HolderMemoryModel,
    V4ObservationModel,
    V4TransactionClassificationModel,
    V4TransactionModel,
)
from backend.domains.v4_ledger.schema import V4_PLUGGY_MAPPING_VERSION

_TRANSFER_TERMS = ("transferencia", "transf ", "pix enviado", "pix recebido", "ted ", "doc ", "entre contas")
_CARD_PAYMENT_TERMS = ("pagamento fatura", "pagto fatura", "pgto fatura", "pagamento de fatura", "pagamento recebido")
_REVERSAL_TERMS = ("estorno", "reembolso", "chargeback", "devolucao", "refund")
_INVESTMENT_TERMS = ("aplicacao ", "resgate ", "aporte ", "rdb ", "cdb ", "tesouro ")

_VALID_NATURES = frozenset({"INCOME", "EXPENSE", "TRANSFER", "CARD_PAYMENT", "INVESTMENT", "REFUND", "IGNORE", "UNDECIDED"})


class ClassificationError(Exception):
    def __init__(self, code: str, status_code: int = 422) -> None:
        super().__init__(code)
        self.code = code
        self.status_code = status_code


@dataclass(frozen=True)
class ClassificationSuggestion:
    economic_nature: str
    category_id: str | None
    classification_source: str
    confidence: Decimal | None
    needs_review: bool
    reason_code: str
    matched_rule_id: str | None = None


class CpuClassifierProtocol(Protocol):
    """Reserved interface for the future lightweight CPU classifier."""

    def suggest(self, *, owner_id: str, tx: V4TransactionModel) -> ClassificationSuggestion | None: ...


class OptionalOllamaSuggesterProtocol(Protocol):
    """Reserved interface for optional local Ollama R5 assistance on ambiguous transactions."""

    def suggest(self, *, owner_id: str, tx: V4TransactionModel) -> ClassificationSuggestion | None: ...


def normalize_match_text(text: str | None) -> str:
    nfkd = unicodedata.normalize("NFKD", (text or "").strip().casefold())
    folded = "".join(ch for ch in nfkd if not unicodedata.combining(ch))
    cleaned = re.sub(r"[^a-z0-9\s]+", " ", folded)
    return re.sub(r"\s+", " ", cleaned).strip()


def derive_merchant_key(tx: V4TransactionModel) -> str:
    base = tx.merchant_name or tx.raw_description or ""
    norm = normalize_match_text(base)
    norm = re.sub(r"\b\d+\b", "", norm)
    return re.sub(r"\s+", " ", norm).strip()[:160]


def detect_critical_economic_nature(
    tx: V4TransactionModel,
    *,
    account_type: str,
    source_operation: str | None = None,
) -> tuple[str, str | None, str] | None:
    """Deterministic economic event detection that runs BEFORE consumption rules/categories."""
    desc = normalize_match_text(tx.raw_description)
    if source_operation == "ESTORNO" and tx.direction == "CREDIT":
        return ("REFUND", "cat_estorno", "SOURCE_CARD_REFUND")
    if source_operation == "CASHBACK" and tx.direction == "CREDIT":
        return ("INCOME", None, "SOURCE_CARD_CASHBACK")
    if source_operation == "PAGAMENTO_FATURA":
        return ("CARD_PAYMENT", "cat_pagamento_fatura", "SOURCE_CARD_SETTLEMENT")
    if tx.reconciliation_flag == "CARD_PAYMENT_CANDIDATE" or any(t in desc for t in _CARD_PAYMENT_TERMS):
        return ("CARD_PAYMENT", "cat_pagamento_fatura", "DETERMINISTIC_CARD_SETTLEMENT")
    if tx.reconciliation_flag == "TRANSFER_CANDIDATE" or any(t in desc for t in _TRANSFER_TERMS):
        return ("TRANSFER", "cat_transferencia", "DETERMINISTIC_TRANSFER")
    if tx.direction == "CREDIT" and any(t in desc for t in _REVERSAL_TERMS):
        return ("REFUND", "cat_estorno", "DETERMINISTIC_REVERSAL")
    if account_type == "INVESTMENT" or any(t in desc for t in _INVESTMENT_TERMS):
        return ("INVESTMENT", "cat_investimentos", "DETERMINISTIC_INVESTMENT_FLOW")
    return None



def _pluggy_operation(db: Session, tx: V4TransactionModel) -> str | None:
    if tx.source_namespace != "PLUGGY":
        return None
    observation = db.get(V4ObservationModel, tx.latest_observation_id)
    if observation is None or observation.owner_id != tx.owner_id:
        return None
    return json.loads(observation.raw_payload_json).get("operationType")

def _rule_matches(rule: V4ClassificationRuleModel, tx: V4TransactionModel) -> bool:
    needle = normalize_match_text(rule.match_value)
    if not needle:
        return False
    if rule.match_field == "ACCOUNT":
        return tx.account_id == rule.match_value
    haystack = normalize_match_text(tx.merchant_name if rule.match_field == "MERCHANT" else tx.raw_description)
    if not haystack and rule.match_field == "MERCHANT":
        haystack = normalize_match_text(tx.raw_description)
    if rule.match_mode == "EXACT":
        return haystack == needle
    if rule.match_mode == "PREFIX":
        return haystack.startswith(needle)
    return needle in haystack


@dataclass(frozen=True)
class ClassificationContext:
    """Pre-loaded per-page classification tables eliminating N+1 SQL queries during ingestion."""

    owner_rules: tuple[V4ClassificationRuleModel, ...]
    holder_memory: dict[str, V4HolderMemoryModel]
    external_mappings: dict[tuple[str, str], V4ExternalCategoryMappingModel]


def load_classification_context(db: Session, *, owner_id: str) -> ClassificationContext:
    """Load rules, holder memory, and versioned external mappings ONCE per ingested page."""
    rules = tuple(
        db.execute(
            select(V4ClassificationRuleModel)
            .where(
                V4ClassificationRuleModel.owner_id == owner_id,
                V4ClassificationRuleModel.is_active.is_(True),
            )
            .order_by(V4ClassificationRuleModel.priority.asc(), V4ClassificationRuleModel.created_at.asc())
        )
        .scalars()
        .all()
    )
    memory = {
        m.merchant_key: m
        for m in db.execute(
            select(V4HolderMemoryModel).where(V4HolderMemoryModel.owner_id == owner_id)
        )
        .scalars()
        .all()
    }
    ext_maps = {
        (m.source_namespace, m.external_category_id): m
        for m in db.execute(
            select(V4ExternalCategoryMappingModel).where(
                V4ExternalCategoryMappingModel.mapping_version == V4_PLUGGY_MAPPING_VERSION
            )
        )
        .scalars()
        .all()
    }
    return ClassificationContext(owner_rules=rules, holder_memory=memory, external_mappings=ext_maps)


_UNSET_OP: Any = object()


def evaluate_transaction_classification(
    db: Session,
    *,
    owner_id: str,
    tx: V4TransactionModel,
    account_type: str,
    ctx: ClassificationContext | None = None,
    source_operation: Any = _UNSET_OP,
    is_new_tx: bool = False,
) -> ClassificationSuggestion:
    """Run the hardened deterministic classification chain without mutating overrides."""
    # Step 1: Preserve existing explicit holder override untouched
    existing = None if is_new_tx else db.get(V4TransactionClassificationModel, tx.id)
    if existing is not None and existing.classification_source == "USER_OVERRIDE":
        if tx.status == "CANCELLED":
            return ClassificationSuggestion(
                economic_nature=existing.economic_nature,
                category_id=existing.category_id,
                classification_source="USER_OVERRIDE",
                confidence=Decimal("1.00"),
                needs_review=True,
                reason_code="SOURCE_CANCELLED_REVIEW_REQUIRED",
                matched_rule_id=existing.matched_rule_id,
            )
        return ClassificationSuggestion(
            economic_nature=existing.economic_nature,
            category_id=existing.category_id,
            classification_source="USER_OVERRIDE",
            confidence=Decimal("1.00"),
            needs_review=False,
            reason_code=existing.reason_code,
            matched_rule_id=existing.matched_rule_id,
        )

    # Step 0 (non-override): Hard status guards BEFORE rules or categories!
    if tx.status == "CANCELLED":
        return ClassificationSuggestion(
            economic_nature="IGNORE",
            category_id=None,
            classification_source="ECONOMIC_DETERMINISTIC",
            confidence=Decimal("1.00"),
            needs_review=False,
            reason_code="SOURCE_CANCELLED_NON_EFFECTIVE",
        )
    if tx.status == "UNKNOWN":
        return ClassificationSuggestion(
            economic_nature="UNDECIDED",
            category_id=None,
            classification_source="ABSTAINED",
            confidence=None,
            needs_review=True,
            reason_code="EXTERNAL_STATUS_UNKNOWN_REVIEW_REQUIRED",
        )

    # Step 2: Critical economic nature guard BEFORE generic consumption rules!
    op_type = _pluggy_operation(db, tx) if source_operation is _UNSET_OP else source_operation
    critical = detect_critical_economic_nature(
        tx, account_type=account_type, source_operation=op_type,
    )

    # Step 3: Approved holder rules (ONLY rules compatible with critical economic guard!)
    if ctx is not None:
        rules = ctx.owner_rules
    else:
        rules = (
            db.execute(
                select(V4ClassificationRuleModel)
                .where(
                    V4ClassificationRuleModel.owner_id == owner_id,
                    V4ClassificationRuleModel.is_active.is_(True),
                )
                .order_by(V4ClassificationRuleModel.priority.asc(), V4ClassificationRuleModel.created_at.asc())
            )
            .scalars()
            .all()
        )
    matched_rules = [
        r
        for r in rules
        if _rule_matches(r, tx)
        and (critical is None or r.target_economic_nature == critical[0])
    ]
    if matched_rules:
        top_prio = matched_rules[0].priority
        same_prio = [r for r in matched_rules if r.priority == top_prio]
        if len(same_prio) == 1:
            rule = same_prio[0]
            return ClassificationSuggestion(
                economic_nature=rule.target_economic_nature,
                category_id=rule.target_category_id,
                classification_source="HOLDER_RULE",
                confidence=Decimal("0.98"),
                needs_review=False,
                reason_code="MATCHED_HOLDER_RULE",
                matched_rule_id=rule.id,
            )
        return ClassificationSuggestion(
            economic_nature=critical[0] if critical else "UNDECIDED",
            category_id=None,
            classification_source="ABSTAINED",
            confidence=None,
            needs_review=True,
            reason_code="CONFLICTING_HOLDER_RULES",
        )

    # Enforce deterministic critical economic nature (refund / transfer / card payment / investment)
    if critical is not None:
        nature, cat_id, reason = critical
        return ClassificationSuggestion(
            economic_nature=nature,
            category_id=cat_id,
            classification_source="ECONOMIC_DETERMINISTIC",
            confidence=Decimal("0.90"),
            needs_review=True,
            reason_code=reason,
        )

    # Step 4: Eligible local holder memory (support >= 2 and zero conflicts)
    merchant_key = derive_merchant_key(tx)
    if merchant_key:
        if ctx is not None:
            mem = ctx.holder_memory.get(merchant_key)
        else:
            mem = db.execute(
                select(V4HolderMemoryModel).where(
                    V4HolderMemoryModel.owner_id == owner_id,
                    V4HolderMemoryModel.merchant_key == merchant_key,
                )
            ).scalar_one_or_none()
        if mem is not None and mem.support_count >= 2 and mem.conflict_count == 0:
            return ClassificationSuggestion(
                economic_nature=mem.target_economic_nature,
                category_id=mem.target_category_id,
                classification_source="HOLDER_MEMORY",
                confidence=Decimal("0.92"),
                needs_review=False,
                reason_code="MATCHED_HOLDER_MEMORY",
            )

    # Step 5: Versioned external category mapping (Pluggy catalog -> canonical taxonomy)
    if tx.raw_provider_category_id:
        if ctx is not None:
            ext_map = ctx.external_mappings.get((tx.source_namespace, tx.raw_provider_category_id))
        else:
            ext_map = db.execute(
                select(V4ExternalCategoryMappingModel).where(
                    V4ExternalCategoryMappingModel.source_namespace == tx.source_namespace,
                    V4ExternalCategoryMappingModel.external_category_id == tx.raw_provider_category_id,
                    V4ExternalCategoryMappingModel.mapping_version == V4_PLUGGY_MAPPING_VERSION,
                )
            ).scalar_one_or_none()
        if ext_map is not None and ext_map.mapping_quality == "EXACT" and ext_map.canonical_category_id:
            nature = ext_map.default_economic_nature or ("INCOME" if tx.direction == "CREDIT" else "EXPENSE")
            return ClassificationSuggestion(
                economic_nature=nature,
                category_id=ext_map.canonical_category_id,
                classification_source="EXTERNAL_CATEGORY_MAPPED",
                confidence=Decimal("0.80"),
                needs_review=True,
                reason_code=f"MAPPED_EXTERNAL_CATEGORY:{V4_PLUGGY_MAPPING_VERSION}",
            )

    # Step 6: Abstain & route to human review
    return ClassificationSuggestion(
        economic_nature="INCOME" if tx.direction == "CREDIT" else "EXPENSE",
        category_id=None,
        classification_source="ABSTAINED",
        confidence=None,
        needs_review=True,
        reason_code="INSUFFICIENT_EVIDENCE_REVIEW_REQUIRED",
    )


def persist_auto_classification(
    db: Session,
    *,
    owner_id: str,
    tx: V4TransactionModel,
    account_type: str,
    ctx: ClassificationContext | None = None,
    source_operation: Any = _UNSET_OP,
    is_new_tx: bool = False,
) -> V4TransactionClassificationModel:
    """Persist deterministic suggestion without ever erasing a prior USER_OVERRIDE."""
    existing = None if is_new_tx else db.get(V4TransactionClassificationModel, tx.id)
    suggestion = evaluate_transaction_classification(
        db,
        owner_id=owner_id,
        tx=tx,
        account_type=account_type,
        ctx=ctx,
        source_operation=source_operation,
        is_new_tx=is_new_tx,
    )
    now = datetime.now(timezone.utc).isoformat()

    if existing is not None and existing.classification_source == "USER_OVERRIDE":
        if tx.status == "CANCELLED" and not existing.needs_review:
            existing.needs_review = True
            existing.reason_code = "SOURCE_CANCELLED_REVIEW_REQUIRED"
        return existing

    after_snapshot = {
        "economic_nature": suggestion.economic_nature,
        "category_id": suggestion.category_id,
        "classification_source": suggestion.classification_source,
        "needs_review": suggestion.needs_review,
        "reason_code": suggestion.reason_code,
    }

    if existing is None:
        cls_row = V4TransactionClassificationModel(
            transaction_id=tx.id,
            owner_id=owner_id,
            economic_nature=suggestion.economic_nature,
            category_id=suggestion.category_id,
            classification_source=suggestion.classification_source,
            confidence_decimal=format(suggestion.confidence, "f") if suggestion.confidence is not None else None,
            needs_review=suggestion.needs_review,
            reason_code=suggestion.reason_code,
            matched_rule_id=suggestion.matched_rule_id,
            decision_revision=1,
            decided_by=None,
            decided_at=now,
        )
        db.add(cls_row)
        db.add(
            V4ClassificationEventModel(
                id=str(uuid.uuid4()),
                transaction_id=tx.id,
                owner_id=owner_id,
                decision_revision=1,
                action="AUTO_SUGGESTED",
                before_json=None,
                after_json=json.dumps(after_snapshot, sort_keys=True),
                actor_id=None,
                reason=suggestion.reason_code,
                occurred_at=now,
            )
        )
        return cls_row

    existing.economic_nature = suggestion.economic_nature
    existing.category_id = suggestion.category_id
    existing.classification_source = suggestion.classification_source
    existing.confidence_decimal = format(suggestion.confidence, "f") if suggestion.confidence is not None else None
    existing.needs_review = suggestion.needs_review
    existing.reason_code = suggestion.reason_code
    existing.matched_rule_id = suggestion.matched_rule_id
    existing.decided_at = now
    return existing


def apply_holder_classification(
    db: Session,
    *,
    owner_id: str,
    transaction_id: str,
    economic_nature: str,
    category_id: str | None,
    expected_revision: int,
    reason: str | None = None,
    create_rule: bool = False,
) -> dict[str, Any]:
    """Apply an explicit holder override (authorization verified), update memory, and optionally create a rule."""
    require_v4_owner_authorization(db, owner_id=owner_id, capability="classify")

    clean_nature = (economic_nature or "").strip().upper()
    if clean_nature not in _VALID_NATURES or clean_nature == "UNDECIDED":
        raise ClassificationError("INVALID_ECONOMIC_NATURE", status_code=422)

    tx = db.execute(
        select(V4TransactionModel).where(
            V4TransactionModel.id == transaction_id,
            V4TransactionModel.owner_id == owner_id,
        )
    ).scalar_one_or_none()
    if tx is None:
        raise ClassificationError("V4_TRANSACTION_NOT_FOUND", status_code=404)

    if category_id is not None:
        cat = db.execute(
            select(V4CategoryModel).where(
                V4CategoryModel.id == category_id,
                V4CategoryModel.archived.is_(False),
                (V4CategoryModel.owner_id.is_(None)) | (V4CategoryModel.owner_id == owner_id),
            )
        ).scalar_one_or_none()
        if cat is None:
            raise ClassificationError("V4_CATEGORY_NOT_FOUND", status_code=422)

    cls_row = db.get(V4TransactionClassificationModel, tx.id)
    if cls_row is None or cls_row.owner_id != owner_id:
        raise ClassificationError("V4_CLASSIFICATION_STATE_MISSING", status_code=409)
    if cls_row.decision_revision != expected_revision:
        raise ClassificationError("V4_CLASSIFICATION_REVISION_CONFLICT", status_code=409)

    now = datetime.now(timezone.utc).isoformat()
    before_snapshot = {
        "economic_nature": cls_row.economic_nature,
        "category_id": cls_row.category_id,
        "classification_source": cls_row.classification_source,
        "needs_review": cls_row.needs_review,
        "reason_code": cls_row.reason_code,
    }
    next_rev = cls_row.decision_revision + 1
    cls_row.economic_nature = clean_nature
    cls_row.category_id = category_id
    cls_row.classification_source = "USER_OVERRIDE"
    cls_row.confidence_decimal = "1.00"
    cls_row.needs_review = False
    cls_row.reason_code = "HOLDER_EXPLICIT_DECISION"
    cls_row.matched_rule_id = None
    cls_row.decision_revision = next_rev
    cls_row.decided_by = owner_id
    cls_row.decided_at = now

    after_snapshot = {
        "economic_nature": clean_nature,
        "category_id": category_id,
        "classification_source": "USER_OVERRIDE",
        "needs_review": False,
        "reason_code": "HOLDER_EXPLICIT_DECISION",
    }
    db.add(
        V4ClassificationEventModel(
            id=str(uuid.uuid4()),
            transaction_id=tx.id,
            owner_id=owner_id,
            decision_revision=next_rev,
            action="USER_OVERRIDE",
            before_json=json.dumps(before_snapshot, sort_keys=True),
            after_json=json.dumps(after_snapshot, sort_keys=True),
            actor_id=owner_id,
            reason=(reason or "").strip()[:240] or "Correção explícita do titular",
            occurred_at=now,
        )
    )

    merchant_key = derive_merchant_key(tx)
    if merchant_key:
        mem = db.execute(
            select(V4HolderMemoryModel).where(
                V4HolderMemoryModel.owner_id == owner_id,
                V4HolderMemoryModel.merchant_key == merchant_key,
            )
        ).scalar_one_or_none()
        if mem is None:
            db.add(
                V4HolderMemoryModel(
                    id=str(uuid.uuid4()),
                    owner_id=owner_id,
                    merchant_key=merchant_key,
                    target_economic_nature=clean_nature,
                    target_category_id=category_id,
                    support_count=1,
                    conflict_count=0,
                    last_confirmed_at=now,
                )
            )
        else:
            if mem.target_economic_nature == clean_nature and mem.target_category_id == category_id:
                mem.support_count += 1
            else:
                mem.conflict_count += 1
                mem.target_economic_nature = clean_nature
                mem.target_category_id = category_id
            mem.last_confirmed_at = now

    created_rule_id: str | None = None
    rule_applied_count = 0
    if create_rule and merchant_key:
        rule = V4ClassificationRuleModel(
            id=str(uuid.uuid4()),
            owner_id=owner_id,
            match_field="MERCHANT" if tx.merchant_name else "DESCRIPTION",
            match_mode="CONTAINS",
            match_value=merchant_key,
            target_economic_nature=clean_nature,
            target_category_id=category_id,
            priority=50,
            is_active=True,
            created_at=now,
        )
        db.add(rule)
        db.flush()
        created_rule_id = rule.id

        # Apply the new rule ONLY to matching non-override rows that pass critical economic & status guards!
        sibling_rows = (
            db.execute(
                select(V4TransactionModel, V4TransactionClassificationModel, V4AccountModel)
                .join(
                    V4TransactionClassificationModel,
                    V4TransactionClassificationModel.transaction_id == V4TransactionModel.id,
                )
                .join(V4AccountModel, V4AccountModel.id == V4TransactionModel.account_id)
                .where(
                    V4TransactionModel.owner_id == owner_id,
                    V4TransactionModel.id != tx.id,
                    V4TransactionModel.status.in_(("POSTED", "PENDING")),
                    V4TransactionClassificationModel.classification_source != "USER_OVERRIDE",
                )
            )
            .all()
        )
        for sib_tx, sib_cls, sib_acct in sibling_rows:
            if not _rule_matches(rule, sib_tx):
                continue
            sib_critical = detect_critical_economic_nature(
                sib_tx, account_type=sib_acct.account_type, source_operation=_pluggy_operation(db, sib_tx),
            )
            if sib_critical is not None and sib_critical[0] != clean_nature:
                continue  # Never allow a generic rule to overwrite a refund, card payment, or transfer!
            sib_before = {
                "economic_nature": sib_cls.economic_nature,
                "category_id": sib_cls.category_id,
                "classification_source": sib_cls.classification_source,
            }
            sib_cls.economic_nature = clean_nature
            sib_cls.category_id = category_id
            sib_cls.classification_source = "HOLDER_RULE"
            sib_cls.confidence_decimal = "0.98"
            sib_cls.needs_review = False
            sib_cls.reason_code = "MATCHED_HOLDER_RULE"
            sib_cls.matched_rule_id = rule.id
            sib_cls.decision_revision += 1
            sib_cls.decided_at = now
            db.add(
                V4ClassificationEventModel(
                    id=str(uuid.uuid4()),
                    transaction_id=sib_tx.id,
                    owner_id=owner_id,
                    decision_revision=sib_cls.decision_revision,
                    action="RULE_APPLIED",
                    before_json=json.dumps(sib_before, sort_keys=True),
                    after_json=json.dumps(
                        {
                            "economic_nature": clean_nature,
                            "category_id": category_id,
                            "classification_source": "HOLDER_RULE",
                            "matched_rule_id": rule.id,
                        },
                        sort_keys=True,
                    ),
                    actor_id=owner_id,
                    reason=f"Regra criada a partir de {tx.id}",
                    occurred_at=now,
                )
            )
            rule_applied_count += 1

    db.commit()
    return {
        "transaction_id": tx.id,
        "decision_revision": next_rev,
        "economic_nature": cls_row.economic_nature,
        "category_id": cls_row.category_id,
        "classification_source": cls_row.classification_source,
        "needs_review": cls_row.needs_review,
        "created_rule_id": created_rule_id,
        "rule_applied_count": rule_applied_count,
    }

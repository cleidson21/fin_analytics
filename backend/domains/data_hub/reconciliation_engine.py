"""Data Hub 04.1 — Governed Read-Only Multi-Origin Reconciliation Proposal Engine.

Architecture & Governance Invariants (DATA_HUB_04_ARCHITECTURE_REPORT.md):
- Strictly read-only: performs ZERO writes to Pierre, Data Hub, or any financial table.
- NEVER mutates certified balances, budget, Health, or AI context (`financial_writes = 0`,
  `financial_effects = None`, `certified_balance_delta = None`, `budget_delta = None`,
  `health_delta = None`).
- Preserves composite identities across namespaces (`PIERRE`, `OFX`, `CSV`, `PLUGGY`) and
  NEVER collapses foreign observations into Pierre `transactions`.
- Similarity NEVER proves economic equivalence or ownership: cross-source matches are surfaced
  as `PROBABLE_DUPLICATE` / `AMOUNT_DIVERGENCE_CANDIDATE` for explicit review.
- Transfers, credit-card bill settlements, and reversals are modelled as relationship proposals
  (`TRANSFER_PAIR_CANDIDATE`, `CARD_SETTLEMENT_CANDIDATE`, `REVERSAL_PAIR_CANDIDATE`) — NEVER
  as deduplication.
- Exact `Decimal` arithmetic throughout; no `float` coercion.
- Deterministic blocking avoids Cartesian-product comparisons.
- Automated-by-default triage: marks each proposal with `requires_human_review` and
  `review_priority` so users only intervene on genuine ambiguities or divergences.
"""
from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
import hashlib
import json
import re
from typing import Any, Sequence
import unicodedata
from uuid import UUID

from sqlalchemy import inspect as sa_inspect, select
from sqlalchemy.orm import Session

from backend.domains.data_hub.contracts import DataHubError, DataHubErrorCode
from backend.domains.data_hub.ledger_identity import (
    LedgerAccount,
    decimal_or_none,
    list_ledger_accounts,
    load_ledger_account,
    make_account_key,
    owner_key,
    parse_account_key,
    signed_ledger_amount,
)
from backend.domains.data_hub.models import (
    DataHubObservedEntryModel,
    DataHubStagedEntryModel,
    DataHubStagingRunModel,
)
from backend.domains.data_hub.preview_engine import normalize_provider_namespace
from backend.domains.pierre.models import Transaction as PierreTransaction

_MAX_PAGE = 500
_MONTH_RE = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")
_REVERSAL_MAX_DAYS = 14

_TRANSFER_KEYWORDS = (
    "transferencia",
    "transf ",
    "pix enviado",
    "pix recebido",
    "pix transf",
    "ted ",
    "doc ",
    "entre contas",
)
_CARD_PAYMENT_KEYWORDS = (
    "pagamento fatura",
    "pagto fatura",
    "pgto fatura",
    "fatura cartao",
    "pagamento de fatura",
    "credito fatura",
    "pagamento recebido",
)
_REVERSAL_KEYWORDS = (
    "estorno",
    "reembolso",
    "chargeback",
    "devolucao",
    "cancelamento",
    "reversal",
    "refund",
)
_CARD_ACCOUNT_TYPES = frozenset({"CREDIT", "CREDIT_CARD", "CREDITLINE", "CARD"})
_BANK_ACCOUNT_TYPES = frozenset({"BANK", "CHECKING", "SAVINGS", "CORRENTE", "POUPANCA"})

_AUTO_CLASSIFIED_KINDS = frozenset({
    "SAME_SOURCE_REPEAT",
    "UNMATCHED_COVERAGE_UNVERIFIED",
})
_HIGH_PRIORITY_KINDS = frozenset({
    "IDENTITY_DIVERGENCE",
    "AMOUNT_DIVERGENCE_CANDIDATE",
    "MULTIPLE_CANDIDATES",
    "SOURCE_STATUS_TRANSITION_REVIEW",
})


@dataclass(frozen=True)
class ReconciliationObservation:
    """Normalized read-only fact from Pierre, Data Hub observed entries, or a staged run."""

    ref: str
    owner_id: str
    source_namespace: str  # PIERRE | OFX | CSV | PLUGGY
    authority: str  # CERTIFIED_PIERRE_LEDGER | OBSERVED_FROM_GOVERNED_DOCUMENT | STAGED_PREVIEW_ONLY
    in_certified_ledger: bool
    institution_code: str | None
    external_account_id: str | None
    canonical_account_id: str
    canonical_account_name: str
    account_type: str
    source_id: str | None
    occurred_on: date
    amount: Decimal
    currency: str
    description: str
    role: str = "ORDINARY"  # ORDINARY | TRANSFER_OUT | TRANSFER_IN | CARD_PAYMENT | CARD_CREDIT | REVERSAL
    status: str = "POSTED"  # POSTED | PENDING
    source_reversal_of: str | None = None
    run_id: str | None = None

    def __post_init__(self) -> None:
        if not self.ref or not self.owner_id or not self.source_namespace or not self.canonical_account_id:
            raise ValueError("Missing scoped identity")
        if not self.amount.is_finite():
            raise ValueError("Non-finite Decimal amount")
        if not re.fullmatch(r"[A-Z]{3}", self.currency):
            raise ValueError("Invalid ISO currency")
        if self.status not in {"POSTED", "PENDING"}:
            raise ValueError("Unsupported observation status")

    @property
    def source_composite_key(self) -> tuple[str, str, str, str, str] | None:
        if not self.source_id:
            return None
        inst = (self.institution_code or "").strip()
        ext_acct = (self.external_account_id or "").strip()
        if self.source_namespace == "PIERRE":
            # Pierre composite identity is (provider, external_id) scoped to canonical account
            return (self.owner_id, "PIERRE", self.canonical_account_id, "PIERRE", self.source_id)
        if not inst or not ext_acct:
            return None
        return (self.owner_id, self.source_namespace, inst, ext_acct, self.source_id)

    @property
    def economic_signature(self) -> tuple[Any, ...]:
        return (
            self.owner_id,
            self.canonical_account_id,
            self.occurred_on,
            self.amount,
            self.currency,
            self.status,
            self.description,
            self.role,
            self.source_reversal_of,
        )

    def to_evidence_dict(self) -> dict[str, Any]:
        return {
            "ref": self.ref,
            "source_namespace": self.source_namespace,
            "authority": self.authority,
            "in_certified_ledger": self.in_certified_ledger,
            "canonical_account_id": self.canonical_account_id,
            "canonical_account_name": self.canonical_account_name,
            "account_type": self.account_type,
            "institution_code": self.institution_code,
            "external_account_id": self.external_account_id,
            "source_id": self.source_id,
            "occurred_on": self.occurred_on.isoformat(),
            "amount": format(self.amount, "f"),
            "currency": self.currency,
            "description": self.description,
            "role": self.role,
            "status": self.status,
            "run_id": self.run_id,
        }


@dataclass(frozen=True)
class SourceCoverageWindow:
    """Declared or observed coverage window per source, canonical account, and currency."""

    owner_id: str
    source_namespace: str
    authority: str
    in_certified_ledger: bool
    canonical_account_id: str
    canonical_account_name: str
    currency: str
    start_date: date | None
    end_date: date | None
    entry_count: int
    complete: bool
    coverage_state: str  # OBSERVED_COMPLETE | PARTIAL | NO_OBSERVATIONS

    def covers(self, row: ReconciliationObservation) -> bool:
        if not self.complete or self.start_date is None or self.end_date is None:
            return False
        return (
            self.owner_id == row.owner_id
            and self.canonical_account_id == row.canonical_account_id
            and self.currency == row.currency
            and self.start_date <= row.occurred_on <= self.end_date
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "source_namespace": self.source_namespace,
            "authority": self.authority,
            "in_certified_ledger": self.in_certified_ledger,
            "canonical_account_id": self.canonical_account_id,
            "canonical_account_name": self.canonical_account_name,
            "currency": self.currency,
            "start_date": self.start_date.isoformat() if self.start_date else None,
            "end_date": self.end_date.isoformat() if self.end_date else None,
            "entry_count": self.entry_count,
            "complete": self.complete,
            "coverage_state": self.coverage_state,
        }


def _normalize_text(text: str) -> str:
    nfkd = unicodedata.normalize("NFKD", (text or "").strip().casefold())
    ascii_folded = "".join(ch for ch in nfkd if not unicodedata.combining(ch))
    return re.sub(r"\s+", " ", ascii_folded).strip()


def _infer_role(
    *,
    amount: Decimal,
    description: str,
    account_type: str,
    entry_type: str | None = None,
    economic_classification: str | None = None,
) -> str:
    """Deterministic, conservative role classification used ONLY to propose relationships."""
    norm_desc = _normalize_text(description)
    norm_type = (entry_type or "").strip().upper()
    norm_acct = (account_type or "").strip().upper()
    norm_cls = (economic_classification or "").strip().upper()

    if norm_type in {"REVERSAL", "REFUND", "ESTORNO"} or any(k in norm_desc for k in _REVERSAL_KEYWORDS):
        return "REVERSAL"

    is_card_acct = norm_acct in _CARD_ACCOUNT_TYPES
    if any(k in norm_desc for k in _CARD_PAYMENT_KEYWORDS):
        if is_card_acct and amount > 0:
            return "CARD_CREDIT"
        if not is_card_acct and amount < 0:
            return "CARD_PAYMENT"

    if (
        norm_type in {"XFER", "TRANSFER", "TRANSFERENCIA"}
        or norm_cls == "TRANSFERENCIA"
        or any(k in norm_desc for k in _TRANSFER_KEYWORDS)
    ):
        return "TRANSFER_OUT" if amount < 0 else "TRANSFER_IN"

    return "ORDINARY"


def _make_proposal(
    kind: str,
    refs: tuple[str, ...],
    reasons: tuple[str, ...],
    by_ref: dict[str, ReconciliationObservation],
) -> dict[str, Any]:
    sorted_refs = sorted(refs)
    sorted_reasons = sorted(set(reasons))
    identity = json.dumps([kind, sorted_refs, sorted_reasons], separators=(",", ":"))
    requires_review = kind not in _AUTO_CLASSIFIED_KINDS
    priority = (
        "INFO"
        if not requires_review
        else "HIGH"
        if kind in _HIGH_PRIORITY_KINDS
        else "MEDIUM"
    )
    return {
        "proposal_id": hashlib.sha256(identity.encode("utf-8")).hexdigest()[:20],
        "kind": kind,
        "requires_human_review": requires_review,
        "review_priority": priority,
        "automation_state": (
            "REQUIRES_REVIEW" if requires_review else "AUTO_CLASSIFIED_OBSERVATIONAL"
        ),
        "evidence_refs": sorted_refs,
        "evidence_items": [by_ref[r].to_evidence_dict() for r in sorted_refs if r in by_ref],
        "reason_codes": sorted_reasons,
        "financial_writes": 0,
        "financial_effects": None,
        "certified_balance_delta": None,
        "budget_delta": None,
        "health_delta": None,
        "decision": "REVIEW_REQUIRED" if requires_review else "AUTO_OBSERVED",
    }


def generate_reconciliation_proposals(
    observations: Sequence[ReconciliationObservation],
    coverages: Sequence[SourceCoverageWindow],
) -> dict[str, Any]:
    """Produce bounded, read-only candidate reconciliation proposals.

    Similarity NEVER establishes ownership, fact identity, or automatic deduplication.
    """
    rows = list(observations)
    if len({r.ref for r in rows}) != len(rows):
        raise ValueError("Repeated local evidence reference")

    by_ref = {r.ref: r for r in rows}

    # 1. Same-source composite identity grouping (exact repeat vs transition vs divergence)
    grouped: dict[tuple[str, str, str, str, str], list[ReconciliationObservation]] = defaultdict(list)
    for row in rows:
        key = row.source_composite_key
        if key is not None:
            grouped[key].append(row)

    proposals: list[dict[str, Any]] = []
    suppressed: set[str] = set()
    for group in grouped.values():
        if len(group) < 2:
            continue
        refs = tuple(r.ref for r in group)
        if len({r.economic_signature for r in group}) == 1:
            proposals.append(
                _make_proposal("SAME_SOURCE_REPEAT", refs, ("SAME_COMPOSITE_ID_AND_FACT",), by_ref)
            )
            suppressed.update(r.ref for r in group[1:])
        else:
            without_status = {
                (
                    r.owner_id,
                    r.canonical_account_id,
                    r.occurred_on,
                    r.amount,
                    r.currency,
                    r.description,
                    r.role,
                    r.source_reversal_of,
                )
                for r in group
            }
            is_transition = (
                len(without_status) == 1 and {r.status for r in group} == {"PENDING", "POSTED"}
            )
            proposals.append(
                _make_proposal(
                    "SOURCE_STATUS_TRANSITION_REVIEW" if is_transition else "IDENTITY_DIVERGENCE",
                    refs,
                    (
                        "PENDING_TO_POSTED_REQUIRES_SOURCE_VERSION_REVIEW"
                        if is_transition
                        else "SAME_COMPOSITE_ID_FACT_CHANGED",
                    ),
                    by_ref,
                )
            )
            suppressed.update(refs)

    usable = [r for r in rows if r.ref not in suppressed]
    usable_refs = {r.ref for r in usable}
    paired: set[str] = set()
    candidate_degree: Counter[str] = Counter()

    # 2. Cross-source economic blocking: (owner_id, canonical_account_id, currency, occurred_on)
    blocks: dict[tuple[str, str, str, date], list[ReconciliationObservation]] = defaultdict(list)
    for row in usable:
        blocks[(row.owner_id, row.canonical_account_id, row.currency, row.occurred_on)].append(row)

    blocked_comparisons = 0
    for block in blocks.values():
        for i, a in enumerate(block):
            for b in block[i + 1 :]:
                if a.source_namespace == b.source_namespace:
                    continue
                if a.status != "POSTED" or b.status != "POSTED":
                    continue
                blocked_comparisons += 1
                if a.amount == b.amount:
                    reasons = ["SAME_ACCOUNT_DATE_AMOUNT_CURRENCY", "CROSS_SOURCE_ID_UNPROVEN"]
                    if _normalize_text(a.description) != _normalize_text(b.description):
                        reasons.append("DESCRIPTION_DIFFERS")
                    proposals.append(
                        _make_proposal("PROBABLE_DUPLICATE", (a.ref, b.ref), tuple(reasons), by_ref)
                    )
                elif _normalize_text(a.description) and _normalize_text(a.description) == _normalize_text(
                    b.description
                ):
                    proposals.append(
                        _make_proposal(
                            "AMOUNT_DIVERGENCE_CANDIDATE",
                            (a.ref, b.ref),
                            ("SAME_ACCOUNT_DATE_DESCRIPTION", "AMOUNT_DIFFERS"),
                            by_ref,
                        )
                    )
                else:
                    continue
                paired.update((a.ref, b.ref))
                candidate_degree.update((a.ref, b.ref))

    # 3. Relationship proposals: Transfers & Credit Card Bill Settlements (NOT deduplication!)
    # Index positive inflows by (owner_id, currency, occurred_on, amount)
    inflow_index: dict[tuple[str, str, date, Decimal], list[ReconciliationObservation]] = defaultdict(list)
    for row in usable:
        if row.status == "POSTED" and row.amount > 0:
            inflow_index[(row.owner_id, row.currency, row.occurred_on, row.amount)].append(row)

    relationship_comparisons = 0
    seen_rel_pairs: set[tuple[str, str, str]] = set()

    for a in usable:
        if a.status != "POSTED" or a.amount >= 0:
            continue
        target_amount = -a.amount
        for b in inflow_index.get((a.owner_id, a.currency, a.occurred_on, target_amount), ()):
            if b.canonical_account_id == a.canonical_account_id:
                continue
            relationship_comparisons += 1

            a_is_bank = a.account_type.upper() in _BANK_ACCOUNT_TYPES
            b_is_card = b.account_type.upper() in _CARD_ACCOUNT_TYPES

            if (a.role == "CARD_PAYMENT" and b.role == "CARD_CREDIT") or (
                a_is_bank and b_is_card and (a.role == "CARD_PAYMENT" or b.role == "CARD_CREDIT")
            ):
                pair_key = ("CARD_SETTLEMENT_CANDIDATE", min(a.ref, b.ref), max(a.ref, b.ref))
                if pair_key not in seen_rel_pairs:
                    seen_rel_pairs.add(pair_key)
                    proposals.append(
                        _make_proposal(
                            "CARD_SETTLEMENT_CANDIDATE",
                            (a.ref, b.ref),
                            ("OPPOSITE_SIGN_BANK_TO_CARD", "RELATION_UNPROVEN"),
                            by_ref,
                        )
                    )
                    paired.update((a.ref, b.ref))
            elif (
                (a.role == "TRANSFER_OUT" and b.role == "TRANSFER_IN")
                or (a.role == "TRANSFER_OUT" and b.role == "ORDINARY" and not b_is_card)
                or (a.role == "ORDINARY" and b.role == "TRANSFER_IN" and not b_is_card)
            ):
                pair_key = ("TRANSFER_PAIR_CANDIDATE", min(a.ref, b.ref), max(a.ref, b.ref))
                if pair_key not in seen_rel_pairs:
                    seen_rel_pairs.add(pair_key)
                    proposals.append(
                        _make_proposal(
                            "TRANSFER_PAIR_CANDIDATE",
                            (a.ref, b.ref),
                            ("OPPOSITE_SIGN_DIFFERENT_ACCOUNT", "RELATION_UNPROVEN"),
                            by_ref,
                        )
                    )
                    paired.update((a.ref, b.ref))

    # 4. Reversal proposals (same account, opposite sign, reversal on same or later date <= 14d)
    by_acct_cur_amt: dict[tuple[str, str, str, Decimal], list[ReconciliationObservation]] = defaultdict(list)
    for row in usable:
        if row.status == "POSTED":
            by_acct_cur_amt[(row.owner_id, row.canonical_account_id, row.currency, row.amount)].append(row)

    seen_rev_pairs: set[tuple[str, str]] = set()
    for rev in usable:
        if rev.role != "REVERSAL" or rev.status != "POSTED":
            continue
        if rev.source_reversal_of:
            orig = by_ref.get(rev.source_reversal_of)
            if (
                orig
                and orig.ref in usable_refs
                and orig.owner_id == rev.owner_id
                and orig.canonical_account_id == rev.canonical_account_id
                and orig.currency == rev.currency
                and orig.amount == -rev.amount
                and orig.occurred_on <= rev.occurred_on
            ):
                pkey = (min(orig.ref, rev.ref), max(orig.ref, rev.ref))
                if pkey not in seen_rev_pairs:
                    seen_rev_pairs.add(pkey)
                    proposals.append(
                        _make_proposal(
                            "REVERSAL_PAIR_CANDIDATE",
                            (orig.ref, rev.ref),
                            ("SOURCE_REVERSAL_REFERENCE", "BOTH_POSTINGS_REMAIN_DISTINCT"),
                            by_ref,
                        )
                    )
                    paired.update((orig.ref, rev.ref))
            continue

        # Implicit reversal candidate on same account & opposite exact Decimal amount within 0..14 days
        candidates = [
            orig
            for orig in by_acct_cur_amt.get(
                (rev.owner_id, rev.canonical_account_id, rev.currency, -rev.amount), ()
            )
            if orig.ref != rev.ref
            and orig.role != "REVERSAL"
            and timedelta(0) <= (rev.occurred_on - orig.occurred_on) <= timedelta(days=_REVERSAL_MAX_DAYS)
        ]
        if len(candidates) == 1:
            orig = candidates[0]
            pkey = (min(orig.ref, rev.ref), max(orig.ref, rev.ref))
            if pkey not in seen_rev_pairs:
                seen_rev_pairs.add(pkey)
                proposals.append(
                    _make_proposal(
                        "REVERSAL_PAIR_CANDIDATE",
                        (orig.ref, rev.ref),
                        ("SAME_ACCOUNT_OPPOSITE_AMOUNT_REVERSAL_HINT", "BOTH_POSTINGS_REMAIN_DISTINCT"),
                        by_ref,
                    )
                )
                paired.update((orig.ref, rev.ref))

    # 5. Unmatched observations: SOURCE_GAP_CANDIDATE only when another source has complete coverage
    for row in usable:
        if row.ref in paired:
            continue
        alt_complete = sorted(
            {c.source_namespace for c in coverages if c.source_namespace != row.source_namespace and c.covers(row)}
        )
        if alt_complete:
            proposals.append(
                _make_proposal(
                    "SOURCE_GAP_CANDIDATE",
                    (row.ref,),
                    ("OTHER_SOURCE_DECLARED_COMPLETE:" + ",".join(alt_complete),),
                    by_ref,
                )
            )
        else:
            proposals.append(
                _make_proposal(
                    "UNMATCHED_COVERAGE_UNVERIFIED",
                    (row.ref,),
                    ("NO_COMPARABLE_COMPLETE_COVERAGE",),
                    by_ref,
                )
            )

    # 6. One-to-many candidate ambiguity marker
    for row in usable:
        if candidate_degree[row.ref] > 1:
            proposals.append(
                _make_proposal(
                    "MULTIPLE_CANDIDATES",
                    (row.ref,),
                    ("ONE_TO_MANY_CANDIDATES", "NO_AUTOMATIC_PAIR_SELECTION"),
                    by_ref,
                )
            )

    # Deterministic ordering: high-priority human review first, then kind, then refs
    priority_rank = {"HIGH": 0, "MEDIUM": 1, "INFO": 2}
    proposals.sort(
        key=lambda p: (
            0 if p["requires_human_review"] else 1,
            priority_rank.get(p["review_priority"], 3),
            p["kind"],
            p["evidence_refs"],
            p["proposal_id"],
        )
    )

    naive_cross_source = sum(
        a.source_namespace != b.source_namespace and a.status == b.status == "POSTED"
        for i, a in enumerate(usable)
        for b in usable[i + 1 :]
    )
    total_comparisons = blocked_comparisons + relationship_comparisons
    saved_pct = (
        round(((naive_cross_source - total_comparisons) / naive_cross_source) * 100.0, 1)
        if naive_cross_source > 0 and total_comparisons <= naive_cross_source
        else 0.0
    )

    by_kind = dict(sorted(Counter(p["kind"] for p in proposals).items()))
    requires_review_count = sum(1 for p in proposals if p["requires_human_review"])
    auto_classified_count = len(proposals) - requires_review_count

    return {
        "contract": "DATA_HUB_04_RECONCILIATION_PROPOSALS.v1",
        "input_count": len(rows),
        "blocking_metrics": {
            "naive_cross_source_comparisons": naive_cross_source,
            "blocked_cross_source_comparisons": blocked_comparisons,
            "relationship_candidate_comparisons": relationship_comparisons,
            "total_candidate_comparisons": total_comparisons,
            "comparisons_saved_pct": saved_pct,
        },
        "attention_summary": {
            "total_proposals": len(proposals),
            "requires_review_count": requires_review_count,
            "auto_classified_count": auto_classified_count,
            "by_kind": by_kind,
        },
        "proposals": proposals,
        "financial_writes": 0,
        "financial_effects": None,
    }


def _month_bounds(month: str) -> tuple[date, date]:
    year_s, mon_s = month.split("-")
    year, mon = int(year_s), int(mon_s)
    start = date(year, mon, 1)
    if mon == 12:
        end = date(year, 12, 31)
    else:
        end = date(year, mon + 1, 1) - timedelta(days=1)
    return start, end


def build_owner_reconciliation_proposals(
    db: Session,
    *,
    owner_id: UUID,
    canonical_account_id: str | None = None,
    month: str | None = None,
    run_id: str | None = None,
    only_ambiguous: bool = False,
    kind: str | None = None,
    limit: int = 100,
    offset: int = 0,
) -> dict[str, Any]:
    """Read-only owner-scoped reconciliation read model over Pierre + Data Hub observed/staged facts."""
    if not 1 <= limit <= _MAX_PAGE or offset < 0:
        raise DataHubError(DataHubErrorCode.DECISION_INVALID, status_code=422)

    start_date: date | None = None
    end_date: date | None = None
    if month is not None and month.strip():
        clean_month = month.strip()
        if not _MONTH_RE.fullmatch(clean_month):
            raise DataHubError(DataHubErrorCode.DATE_LAYOUT_UNSUPPORTED, status_code=422)
        start_date, end_date = _month_bounds(clean_month)
    else:
        clean_month = None

    owner_hex = owner_key(owner_id)
    accounts_map: dict[str, LedgerAccount] = {}
    if canonical_account_id and canonical_account_id.strip():
        ref = parse_account_key(canonical_account_id)
        acct = load_ledger_account(db, ref)
        accounts_map[acct.ref.key] = acct
    else:
        for acct in list_ledger_accounts(db):
            accounts_map[acct.ref.key] = acct

    observations: list[ReconciliationObservation] = []
    # Track per-(source, account, currency) observed bounds for coverage reporting
    cov_tracker: dict[tuple[str, str, str], dict[str, Any]] = {}

    def _track_cov(obs: ReconciliationObservation, *, complete_hint: bool) -> None:
        ckey = (obs.source_namespace, obs.canonical_account_id, obs.currency)
        bucket = cov_tracker.get(ckey)
        if bucket is None:
            cov_tracker[ckey] = {
                "source_namespace": obs.source_namespace,
                "authority": obs.authority,
                "in_certified_ledger": obs.in_certified_ledger,
                "canonical_account_id": obs.canonical_account_id,
                "canonical_account_name": obs.canonical_account_name,
                "currency": obs.currency,
                "start_date": obs.occurred_on,
                "end_date": obs.occurred_on,
                "entry_count": 1,
                "complete": complete_hint,
            }
        else:
            bucket["entry_count"] += 1
            if obs.occurred_on < bucket["start_date"]:
                bucket["start_date"] = obs.occurred_on
            if obs.occurred_on > bucket["end_date"]:
                bucket["end_date"] = obs.occurred_on
            bucket["complete"] = bucket["complete"] or complete_hint

    # 1. Load certified Pierre ledger rows (READ-ONLY)
    for acct_key, acct in accounts_map.items():
        stmt = select(PierreTransaction).where(
            PierreTransaction.account_provider == acct.ref.provider,
            PierreTransaction.account_external_id == acct.ref.external_id,
        )
        if start_date is not None:
            stmt = stmt.where(PierreTransaction.date >= datetime.combine(start_date, datetime.min.time()))
        if end_date is not None:
            stmt = stmt.where(PierreTransaction.date <= datetime.combine(end_date, datetime.max.time()))

        for row in db.execute(
            stmt.order_by(PierreTransaction.date.asc(), PierreTransaction.external_id.asc())
        ).scalars():
            raw_cur = str(row.currency or "").strip().upper()
            if not re.fullmatch(r"[A-Z]{3}", raw_cur):
                continue
            amount = signed_ledger_amount(row.type, Decimal(str(row.amount)))
            tx_date = row.date.date() if isinstance(row.date, datetime) else row.date
            raw_status = str(row.status or "POSTED").strip().upper()
            status = "PENDING" if raw_status == "PENDING" else "POSTED"
            desc = str(row.custom_description or row.description or "")
            role = _infer_role(
                amount=amount,
                description=desc,
                account_type=acct.account_type,
                entry_type=str(row.type or ""),
                economic_classification=str(row.economic_classification or ""),
            )
            obs = ReconciliationObservation(
                ref=f"pierre:{row.provider}:{row.external_id}",
                owner_id=owner_hex,
                source_namespace="PIERRE",
                authority="CERTIFIED_PIERRE_LEDGER",
                in_certified_ledger=True,
                institution_code=None,
                external_account_id=None,
                canonical_account_id=acct_key,
                canonical_account_name=acct.name,
                account_type=acct.account_type,
                source_id=str(row.external_id),
                occurred_on=tx_date,
                amount=amount,
                currency=raw_cur,
                description=desc,
                role=role,
                status=status,
            )
            observations.append(obs)
            # Certified Pierre ledger covers the observed window of that account
            _track_cov(obs, complete_hint=True)

    # 2. Load Data Hub observed entries (READ-ONLY) if schema is present
    inspector = sa_inspect(db.get_bind())
    has_observed_table = inspector.has_table(DataHubObservedEntryModel.__tablename__)
    has_staging_table = inspector.has_table(DataHubStagingRunModel.__tablename__)
    data_hub_schema_pending = not (has_observed_table and has_staging_table)

    if has_observed_table:
        obs_stmt = select(DataHubObservedEntryModel).where(
            DataHubObservedEntryModel.owner_id == owner_hex
        )
        if clean_month is not None:
            obs_stmt = obs_stmt.where(DataHubObservedEntryModel.competence_month == clean_month)
        if canonical_account_id and canonical_account_id.strip():
            acct_ref = parse_account_key(canonical_account_id)
            obs_stmt = obs_stmt.where(
                DataHubObservedEntryModel.canonical_provider == acct_ref.provider,
                DataHubObservedEntryModel.canonical_external_id == acct_ref.external_id,
            )

        for row in db.execute(
            obs_stmt.order_by(DataHubObservedEntryModel.effective_date.asc(), DataHubObservedEntryModel.id.asc())
        ).scalars():
            amount = decimal_or_none(row.amount_decimal_text)
            raw_cur = str(row.currency or "").strip().upper()
            if amount is None or not re.fullmatch(r"[A-Z]{3}", raw_cur):
                continue
            acct_key = make_account_key(row.canonical_provider, row.canonical_external_id)
            acct_meta = accounts_map.get(acct_key)
            acct_name = acct_meta.name if acct_meta else acct_key
            acct_type = acct_meta.account_type if acct_meta else "CHECKING"
            ns = normalize_provider_namespace(row.source_namespace)
            obs = ReconciliationObservation(
                ref=f"observed:{row.id}",
                owner_id=owner_hex,
                source_namespace=ns,
                authority="OBSERVED_FROM_GOVERNED_DOCUMENT",
                in_certified_ledger=False,
                institution_code=str(row.institution_code),
                external_account_id=str(row.external_account_id),
                canonical_account_id=acct_key,
                canonical_account_name=acct_name,
                account_type=acct_type,
                source_id=row.fitid,
                occurred_on=date.fromisoformat(row.effective_date),
                amount=amount,
                currency=raw_cur,
                description=str(row.description or ""),
                role=_infer_role(
                    amount=amount,
                    description=str(row.description or ""),
                    account_type=acct_type,
                    entry_type=str(row.entry_type or ""),
                ),
                status="POSTED",
                run_id=row.run_id,
            )
            observations.append(obs)
            _track_cov(obs, complete_hint=False)

    # 3. Optional staged run comparison (READ-ONLY) so users can compare staged OFX/CSV runs even while confirmation is disabled
    included_run_id: str | None = None
    if run_id and run_id.strip():
        if data_hub_schema_pending:
            raise DataHubError(DataHubErrorCode.SCHEMA_PENDING, status_code=503)
        run_row = db.execute(
            select(DataHubStagingRunModel).where(
                DataHubStagingRunModel.id == run_id.strip(),
                DataHubStagingRunModel.owner_id == owner_hex,
            )
        ).scalar_one_or_none()
        if run_row is None:
            raise DataHubError(DataHubErrorCode.RUN_NOT_FOUND, status_code=404)
        included_run_id = run_row.id

        staged_acct_key = (
            make_account_key(run_row.canonical_provider, run_row.canonical_external_id)
            if run_row.canonical_provider and run_row.canonical_external_id
            else f"unlinked:{run_row.institution_code}:{run_row.external_account_id}"
        )
        staged_acct_meta = accounts_map.get(staged_acct_key)
        staged_acct_name = staged_acct_meta.name if staged_acct_meta else staged_acct_key
        staged_acct_type = staged_acct_meta.account_type if staged_acct_meta else "CHECKING"

        staged_stmt = select(DataHubStagedEntryModel).where(
            DataHubStagedEntryModel.run_id == run_row.id
        )
        if clean_month is not None:
            staged_stmt = staged_stmt.where(DataHubStagedEntryModel.competence_month == clean_month)

        for entry in db.execute(staged_stmt.order_by(DataHubStagedEntryModel.row_number.asc())).scalars():
            amount = decimal_or_none(entry.amount_decimal_text)
            raw_cur = str(entry.currency or "").strip().upper()
            if amount is None or not re.fullmatch(r"[A-Z]{3}", raw_cur):
                continue
            ns = normalize_provider_namespace(entry.source_namespace)
            eff_type = entry.external_account_type or staged_acct_type
            obs = ReconciliationObservation(
                ref=f"staged:{run_row.id}:row:{entry.row_number}",
                owner_id=owner_hex,
                source_namespace=ns,
                authority="STAGED_PREVIEW_ONLY",
                in_certified_ledger=False,
                institution_code=str(entry.institution_code),
                external_account_id=str(entry.external_account_id),
                canonical_account_id=staged_acct_key,
                canonical_account_name=staged_acct_name,
                account_type=eff_type,
                source_id=entry.fitid,
                occurred_on=date.fromisoformat(entry.effective_date),
                amount=amount,
                currency=raw_cur,
                description=str(entry.description or ""),
                role=_infer_role(
                    amount=amount,
                    description=str(entry.description or ""),
                    account_type=eff_type,
                    entry_type=str(entry.entry_type or ""),
                ),
                status="POSTED",
                run_id=run_row.id,
            )
            observations.append(obs)
            _track_cov(obs, complete_hint=False)

    coverages = [
        SourceCoverageWindow(
            owner_id=owner_hex,
            source_namespace=b["source_namespace"],
            authority=b["authority"],
            in_certified_ledger=b["in_certified_ledger"],
            canonical_account_id=b["canonical_account_id"],
            canonical_account_name=b["canonical_account_name"],
            currency=b["currency"],
            start_date=b["start_date"],
            end_date=b["end_date"],
            entry_count=b["entry_count"],
            complete=b["complete"],
            coverage_state="OBSERVED_COMPLETE" if b["complete"] else "PARTIAL",
        )
        for b in sorted(
            cov_tracker.values(),
            key=lambda x: (x["source_namespace"], x["canonical_account_id"], x["currency"]),
        )
    ]

    result = generate_reconciliation_proposals(observations, coverages)
    all_proposals = result["proposals"]

    filtered = all_proposals
    if only_ambiguous:
        filtered = [p for p in filtered if p["requires_human_review"]]
    if kind and kind.strip():
        target_kind = kind.strip().upper()
        filtered = [p for p in filtered if p["kind"] == target_kind]

    page = filtered[offset : offset + limit]

    return {
        "contract": result["contract"],
        "evaluated_at": datetime.now(timezone.utc).isoformat(),
        "scope": {
            "canonical_account_id": canonical_account_id,
            "month": clean_month,
            "run_id": included_run_id,
            "only_ambiguous": only_ambiguous,
            "kind": kind.strip().upper() if kind and kind.strip() else None,
        },
        "governance": {
            "read_only": True,
            "financial_writes": 0,
            "financial_effects": None,
            "in_certified_ledger_modified": False,
            "used_by_budget_or_balance_engines": False,
            "used_by_health_engine": False,
            "data_hub_schema_pending": data_hub_schema_pending,
            "limits_notice": (
                "Propostas exclusivamente em modo leitura. Nenhuma proposta altera o ledger "
                "certificado Pierre, saldos, orçamento ou Health."
            ),
        },
        "source_coverage": [c.to_dict() for c in coverages],
        "blocking_metrics": result["blocking_metrics"],
        "attention_summary": result["attention_summary"],
        "items": page,
        "total": len(filtered),
        "limit": limit,
        "offset": offset,
    }

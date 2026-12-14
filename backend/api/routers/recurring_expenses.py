"""Owner reviewed recurring-expense evidence over the certified Pierre ledger."""
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
import hashlib
import json

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from backend.api.dependencies.auth import get_current_user
from backend.api.dependencies.legacy_financial import require_certified_legacy_financial_scope
from backend.application.dtos.user_response_dto import UserResponseDTO
from backend.application.services.local_ledger_scope import CertifiedLedgerScope
from backend.domains.pierre.monetary import LedgerMoneyResolver
from backend.domains.pierre.models import Transaction
from backend.domains.recurring_expenses import ExpenseObservation, detect_expenses
from backend.domains.recurring_estimates import estimate_candidates
from backend.domains.smart_context.recurring_income import normalize_recurring_description

router = APIRouter(prefix="/recurring-expenses", tags=["Recurring Expenses"])
DECISIONS = {"CONFIRMED", "REJECTED", "REVIEW"}
PAYMENT_MARKERS = ("pagamento de fatura", "pagamento fatura", "pagamento do cartao",
                   "pagamento cartao de credito", "credit card payment", "bill payment",
                   "invoice payment", "fatura cartao")


class DecisionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    decision: str
    evidence_fingerprint: str = Field(pattern=r"^sha256:[0-9a-f]{64}$")
    expected_revision: int = Field(ge=0)


def _ready(scope: CertifiedLedgerScope) -> None:
    available = scope.db.execute(text(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name='recurring_expense_decisions'"
    )).scalar_one_or_none()
    if available is None:
        raise HTTPException(503, detail={"code": "RECURRING_EXPENSE_SCHEMA_PENDING"})


def _reference_date(as_of: date | None) -> date:
    reference = as_of or date.today()
    if reference > date.today() or reference.year < 2000:
        raise HTTPException(422, detail="Data de referência inválida")
    return reference


def _opaque(*parts: str) -> str:
    value = json.dumps(parts, ensure_ascii=False, separators=(",", ":"))
    return "sha256:" + hashlib.sha256(value.encode()).hexdigest()


def _payment_of_invoice(value: str | None) -> bool:
    if not value or not value.strip():
        return False
    normalized = normalize_recurring_description(value)
    return any(marker in normalized for marker in PAYMENT_MARKERS)


def _observations(scope: CertifiedLedgerScope, as_of: date) -> tuple[ExpenseObservation, ...]:
    money = LedgerMoneyResolver(scope.certificate.accounts)
    month_index = as_of.year * 12 + as_of.month - 1
    observations = []
    start_index = month_index - 11
    window_start = f"{start_index // 12}-{start_index % 12 + 1:02d}-01"
    window_end = (as_of + timedelta(days=1)).isoformat()
    rows = scope.db.query(Transaction).filter(
        Transaction.governance_status == "CLASSIFIED",
        Transaction.economic_classification == "SAIDA",
        Transaction.date >= window_start,
        Transaction.date < window_end,
    ).all()
    for tx in rows:
        if (tx.date.date() > as_of or tx.amount == Decimal(0)
                or tx.type.upper() in {"REFUND", "REVERSAL", "ESTORNO", "CREDIT",
                                       "BILL_PAYMENT", "CREDIT_CARD_PAYMENT", "TRANSFER",
                                       "TED", "INTERNAL_TRANSFER", "INVESTMENT_TRANSFER"}
                or (tx.total_installments or 0) > 1
                or tx.installment_number is not None
                or _payment_of_invoice(tx.effective_category)
                or _payment_of_invoice(tx.effective_description)
                or not (tx.effective_description or "").strip()):
            continue
        resolved = money.resolve(tx)
        observations.append(ExpenseObservation(
            source_key=_opaque("transaction", tx.provider, tx.external_id),
            provider=tx.provider,
            account_scope=_opaque("account", tx.account_provider, tx.account_external_id),
            merchant=tx.merchant_name or "",
            description=tx.effective_description,
            category_provider=tx.custom_category_provider or tx.provider,
            category_name=tx.custom_category_name or tx.category or "Sem categoria",
            occurred_on=tx.date.date(),
            original_amount=tx.amount,
            original_currency=tx.currency,
            amount_brl=abs(resolved.brl_amount) if resolved.brl_amount is not None else None,
            money_source=resolved.source,
            provisional=resolved.status == "PROVISIONAL",
        ))
    return tuple(observations)


def _candidates(scope: CertifiedLedgerScope, owner_id, as_of: date) -> list[dict]:
    candidates = detect_expenses(_observations(scope, as_of), as_of=as_of)
    labels = scope.db.info.get("owned_category_labels", {})
    for item in candidates:
        if item["category_provider"] == "finanalytics":
            item["category_display_name"] = labels.get(item["category_name"], {}).get("display_name", item["category_name"])
        else:
            item["category_display_name"] = item["category_name"]
    rows = scope.db.execute(text(
        "SELECT candidate_id,decision,evidence_fingerprint,revision,display_name,"
        "category_provider,category_name,observed_count,last_occurrence_on,updated_at "
        "FROM recurring_expense_decisions WHERE user_id=:owner"
    ), {"owner": owner_id.hex}).mappings().all()
    decisions = {row["candidate_id"]: row for row in rows}
    for item in candidates:
        decision = decisions.pop(item["candidate_id"], None)
        item["decision"] = decision["decision"] if decision else None
        item["decision_revision"] = decision["revision"] if decision else 0
        item["decision_updated_at"] = decision["updated_at"] if decision else None
        item["state"] = ("CANDIDATE" if decision is None else
                         "REVIEW_REQUIRED" if decision["evidence_fingerprint"] != item["evidence_fingerprint"]
                         else decision["decision"])
    for row in decisions.values():
        candidates.append({
            "candidate_id": row["candidate_id"], "evidence_fingerprint": row["evidence_fingerprint"],
            "display_name": row["display_name"], "category_provider": row["category_provider"],
            "category_name": row["category_name"], "periodicity": "UNDETERMINED",
            "category_display_name": labels.get(row["category_name"], {}).get("display_name", row["category_name"]),
            "first_occurrence_on": None, "last_occurrence_on": row["last_occurrence_on"],
            "observed_months": [], "occurrence_count": 0, "window_start": None,
            "window_end": as_of.isoformat(), "current_month_partial": None,
            "money_coverage": "UNAVAILABLE", "observed_total_brl": None,
            "uncovered_count": 0,
            "last_amount_brl": None, "duplicate_like": False,
            "estimated_monthly_brl": None, "annual_equivalent_brl": None,
            "estimation_status": "METHOD_NOT_APPROVED", "source": "GOVERNED_PIERRE_EXPENSES",
            "occurrences": [], "decision": row["decision"],
            "decision_revision": row["revision"], "decision_updated_at": row["updated_at"],
            "state": "STALE",
        })
    return sorted(candidates, key=lambda item: (item["last_occurrence_on"] or "", item["candidate_id"]), reverse=True)


@router.get("")
def list_recurring_expenses(
    as_of: date | None = Query(default=None),
    include_occurrences: bool = Query(
        default=True, description="Compatibilidade: false omite ocorrências da lista; consulte-as sob demanda."),
    current_user: UserResponseDTO = Depends(get_current_user),
    scope: CertifiedLedgerScope = Depends(require_certified_legacy_financial_scope),
):
    _ready(scope)
    reference = _reference_date(as_of)
    candidates, estimate_summary = estimate_candidates(_candidates(scope, current_user.id, reference))
    if not include_occurrences:
        candidates = [{key: value for key, value in item.items() if key != "occurrences"}
                      for item in candidates]
    return {"as_of": reference.isoformat(), "source": "GOVERNED_PIERRE_EXPENSES",
            "candidates": candidates, "estimate_summary": estimate_summary}


@router.get("/{candidate_id}/occurrences")
def recurring_expense_occurrences(
    candidate_id: str,
    as_of: date | None = Query(default=None),
    current_user: UserResponseDTO = Depends(get_current_user),
    scope: CertifiedLedgerScope = Depends(require_certified_legacy_financial_scope),
):
    """Read current evidence on demand; never copies transactions or decisions."""
    _ready(scope)
    reference = _reference_date(as_of)
    item = next((candidate for candidate in _candidates(scope, current_user.id, reference)
                 if candidate["candidate_id"] == candidate_id), None)
    if item is None:
        raise HTTPException(404, detail="Candidato indisponível")
    return {
        "candidate_id": candidate_id,
        "as_of": reference.isoformat(),
        "evidence_fingerprint": item["evidence_fingerprint"],
        "state": item["state"],
        "occurrence_count": item["occurrence_count"],
        "money_coverage": item["money_coverage"],
        "occurrences": item["occurrences"],
    }


@router.put("/{candidate_id}/decision", name="set_recurring_expense_decision")
def set_recurring_expense_decision(
    candidate_id: str,
    body: DecisionRequest,
    as_of: date | None = Query(default=None),
    current_user: UserResponseDTO = Depends(get_current_user),
    scope: CertifiedLedgerScope = Depends(require_certified_legacy_financial_scope),
):
    _ready(scope)
    if body.decision not in DECISIONS:
        raise HTTPException(422, detail="Decisão inválida")
    reference = _reference_date(as_of)
    scope.begin_write("governance.write")
    db = scope.db
    item = next((value for value in detect_expenses(_observations(scope, reference), as_of=reference)
                 if value["candidate_id"] == candidate_id), None)
    if item is None:
        raise HTTPException(404, detail="Candidato indisponível")
    if item["evidence_fingerprint"] != body.evidence_fingerprint:
        raise HTTPException(409, detail="Evidência alterada; recarregue")
    key = {"owner": current_user.id.hex, "candidate": candidate_id}
    previous = db.execute(text(
        "SELECT revision FROM recurring_expense_decisions WHERE user_id=:owner AND candidate_id=:candidate"
    ), key).scalar_one_or_none()
    if (previous or 0) != body.expected_revision:
        raise HTTPException(409, detail="Decisão alterada em outra sessão")
    revision = body.expected_revision + 1
    values = dict(**key, decision=body.decision, fingerprint=body.evidence_fingerprint,
                  revision=revision, previous=body.expected_revision,
                  display_name=item["display_name"][:255],
                  provider=item["category_provider"][:64],
                  name=item["category_name"][:255], count=item["occurrence_count"],
                  last=item["last_occurrence_on"],
                  periodicity=item["periodicity"], coverage=item["money_coverage"],
                  total=item["observed_total_brl"],
                  sources=json.dumps([value["source_key"] for value in item["occurrences"]],
                                     separators=(",", ":")),
                  changed_at=datetime.now(timezone.utc).isoformat(timespec="microseconds"))
    try:
        if previous is None:
            result = db.execute(text(
                "INSERT INTO recurring_expense_decisions(user_id,candidate_id,decision,evidence_fingerprint,"
                "revision,display_name,category_provider,category_name,observed_count,last_occurrence_on,updated_at) "
                "VALUES(:owner,:candidate,:decision,:fingerprint,:revision,:display_name,:provider,:name,:count,:last,:changed_at)"
            ), values)
        else:
            result = db.execute(text(
                "UPDATE recurring_expense_decisions SET decision=:decision,evidence_fingerprint=:fingerprint,"
                "revision=:revision,display_name=:display_name,category_provider=:provider,category_name=:name,"
                "observed_count=:count,last_occurrence_on=:last,updated_at=:changed_at "
                "WHERE user_id=:owner AND candidate_id=:candidate AND revision=:previous"
            ), values)
        if result.rowcount != 1:
            raise HTTPException(409, detail="Decisão alterada em outra sessão")
        db.execute(text(
            "INSERT INTO recurring_expense_events(user_id,candidate_id,decision,evidence_fingerprint,"
            "revision,observed_count,last_occurrence_on,periodicity,money_coverage,"
            "observed_total_brl,source_keys_json,changed_at) "
            "VALUES(:owner,:candidate,:decision,:fingerprint,:revision,:count,:last,"
            ":periodicity,:coverage,:total,:sources,:changed_at)"
        ), values)
        db.commit()
    except HTTPException:
        db.rollback()
        raise
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, detail="Decisão alterada em outra sessão") from None
    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(503, detail="Decisão indisponível") from None
    return {"candidate_id": candidate_id, "decision": body.decision, "revision": revision}


@router.get("/{candidate_id}/history")
def recurring_expense_history(
    candidate_id: str,
    current_user: UserResponseDTO = Depends(get_current_user),
    scope: CertifiedLedgerScope = Depends(require_certified_legacy_financial_scope),
):
    _ready(scope)
    rows = scope.db.execute(text(
        "SELECT decision,revision,evidence_fingerprint,observed_count,last_occurrence_on,"
        "periodicity,money_coverage,observed_total_brl,source_keys_json,changed_at "
        "FROM recurring_expense_events WHERE user_id=:owner AND candidate_id=:candidate ORDER BY revision"
    ), {"owner": current_user.id.hex, "candidate": candidate_id}).mappings().all()
    return [{**{key: value for key, value in row.items() if key != "source_keys_json"},
             "source_keys": json.loads(row["source_keys_json"])} for row in rows]

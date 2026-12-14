"""Declared monthly limits combined with certified governed expense reads."""
from datetime import date, datetime, timezone
from decimal import Decimal, InvalidOperation
import re

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from backend.api.dependencies.auth import get_current_user
from backend.api.dependencies.legacy_financial import require_certified_legacy_financial_scope
from backend.application.dtos.user_response_dto import UserResponseDTO
from backend.application.services.local_ledger_scope import CertifiedLedgerScope
from backend.domains.pierre.models import Category, Transaction
from backend.domains.pierre.monetary import LedgerMoneyResolver
from backend.domains.pierre.repository import GovernedFinancialQuery
from backend.domains.pierre.owned_categories import OWN_PROVIDER, category_label, owned_labels

router = APIRouter(prefix="/budget/monthly", tags=["Monthly Budget"])
MONTH = re.compile(r"^[0-9]{4}-(0[1-9]|1[0-2])$")
AMOUNT = re.compile(r"^(0|[1-9][0-9]{0,9})(\.[0-9]{2})?$")


class BudgetLimitRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    month: str
    category_provider: str = Field(min_length=1)
    category_name: str = Field(min_length=1)
    limit_brl: str
    expected_revision: int = Field(ge=0)


def require_month(month: str) -> str:
    if not MONTH.fullmatch(month):
        raise HTTPException(422, detail="Competência inválida")
    return month


def ready(scope: CertifiedLedgerScope) -> None:
    available = scope.db.execute(text(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name='monthly_category_budgets'"
    )).scalar_one_or_none()
    if available is None:
        raise HTTPException(503, detail={"code": "MONTHLY_BUDGET_SCHEMA_PENDING"})


@router.get("/categories")
def budget_categories(
    current_user: UserResponseDTO = Depends(get_current_user),
    scope: CertifiedLedgerScope = Depends(require_certified_legacy_financial_scope),
):
    ready(scope)
    labels = owned_labels(scope.db, current_user.id)
    return [dict(provider=row.provider, name=row.name,
                 **({"display_name": category_label(row.provider, row.name, labels)}
                    if row.provider == OWN_PROVIDER else {}))
            for row in scope.db.query(Category).order_by(Category.provider, Category.name)
            if row.provider != OWN_PROVIDER or (row.name in labels and not labels[row.name]["archived"])]


@router.get("/{month}")
def monthly_budget(
    month: str,
    current_user: UserResponseDTO = Depends(get_current_user),
    scope: CertifiedLedgerScope = Depends(require_certified_legacy_financial_scope),
):
    require_month(month)
    ready(scope)
    db = scope.db
    owner = current_user.id.hex
    limits = db.execute(text(
        "SELECT category_provider, category_name, limit_brl, revision FROM monthly_category_budgets "
        "WHERE user_id=:owner AND month=:month"
    ), {"owner": owner, "month": month}).all()
    by_category = {(row.category_provider, row.category_name): row for row in limits}
    labels = owned_labels(db, current_user.id)
    money_resolver = LedgerMoneyResolver(scope.certificate.accounts)
    expenses = GovernedFinancialQuery(money_resolver)._expenses(db, month)
    spending: dict[tuple[str, str], dict] = {}
    for tx in expenses:
        key = (tx.custom_category_provider or tx.provider,
               tx.custom_category_name or tx.category or "Sem categoria")
        item = spending.setdefault(key, {"amount": Decimal("0.00"), "uncovered_count": 0, "provisional": False})
        money = money_resolver.resolve(tx)
        if money.brl_amount is None:
            item["uncovered_count"] += 1
        else:
            item["amount"] += abs(money.brl_amount)
            item["provisional"] |= money.status == "PROVISIONAL"

    categories = []
    for key in sorted(set(by_category) | set(spending)):
        limit_row = by_category.get(key)
        expense = spending.get(key, {"amount": Decimal("0.00"), "uncovered_count": 0, "provisional": False})
        limit = Decimal(limit_row.limit_brl) if limit_row else None
        realized = expense["amount"] if key in spending and expense["uncovered_count"] == 0 else None
        difference = limit - realized if limit is not None and realized is not None else None
        categories.append({
            "category_provider": key[0], "category_name": key[1],
            "category_display_name": category_label(key[0], key[1], labels),
            "limit_brl": str(limit) if limit is not None else None,
            "revision": limit_row.revision if limit_row else 0,
            "realized_brl": str(realized) if realized is not None else None,
            "remaining_brl": str(max(difference, Decimal(0))) if difference is not None else None,
            "exceeded_brl": str(max(-difference, Decimal(0))) if difference is not None else None,
            "used_percent": str((realized / limit * 100).quantize(Decimal("0.01")))
                            if limit is not None and limit > 0 and realized is not None else None,
            "uncovered_count": expense["uncovered_count"], "provisional": expense["provisional"],
        })
    covered = all(row["uncovered_count"] == 0 for row in categories)
    return {
        "month": month,
        "partial_month": month == date.today().strftime("%Y-%m"),
        "planned_brl": str(sum((Decimal(row.limit_brl) for row in limits), Decimal(0))) if limits else None,
        "realized_brl": str(sum((Decimal(row["realized_brl"]) for row in categories
                                 if row["realized_brl"] is not None), Decimal(0)))
                        if covered and spending else None,
        "provisional": any(row["provisional"] for row in categories),
        "categories": categories,
    }


@router.put("/limits", name="set_monthly_budget_limit")
def set_monthly_budget_limit(
    body: BudgetLimitRequest,
    current_user: UserResponseDTO = Depends(get_current_user),
    scope: CertifiedLedgerScope = Depends(require_certified_legacy_financial_scope),
):
    require_month(body.month)
    ready(scope)
    if not AMOUNT.fullmatch(body.limit_brl):
        raise HTTPException(422, detail="Limite monetário inválido")
    try:
        amount = Decimal(body.limit_brl)
    except InvalidOperation:
        raise HTTPException(422, detail="Limite monetário inválido") from None
    scope.begin_write("governance.write")
    db = scope.db
    key = dict(owner=current_user.id.hex, month=body.month, provider=body.category_provider, name=body.category_name)
    category = db.query(Category).filter_by(provider=body.category_provider, name=body.category_name).one_or_none()
    if category is None:
        raise HTTPException(422, detail="Categoria não encontrada")
    if body.category_provider == OWN_PROVIDER:
        own = owned_labels(db, current_user.id).get(body.category_name)
        if own is None or (own["archived"] and body.expected_revision == 0):
            raise HTTPException(422, detail="Categoria própria indisponível")
    previous = db.execute(text(
        "SELECT revision FROM monthly_category_budgets WHERE user_id=:owner AND month=:month "
        "AND category_provider=:provider AND category_name=:name"
    ), key).scalar_one_or_none()
    if (previous or 0) != body.expected_revision:
        raise HTTPException(409, detail="Limite alterado em outra sessão")
    revision = body.expected_revision + 1
    values = dict(**key, amount=str(amount), previous=body.expected_revision, revision=revision,
                  changed_at=datetime.now(timezone.utc).isoformat(timespec="microseconds"))
    try:
        if previous is None:
            result = db.execute(text(
                "INSERT INTO monthly_category_budgets(user_id, month, category_provider, category_name, limit_brl, revision) "
                "VALUES (:owner, :month, :provider, :name, :amount, :revision)"
            ), values)
        else:
            result = db.execute(text(
                "UPDATE monthly_category_budgets SET limit_brl=:amount, revision=:revision "
                "WHERE user_id=:owner AND month=:month AND category_provider=:provider "
                "AND category_name=:name AND revision=:previous"
            ), values)
        if result.rowcount != 1:
            raise HTTPException(409, detail="Limite alterado em outra sessão")
        db.execute(text(
            "INSERT INTO monthly_budget_events(user_id, month, category_provider, category_name, revision, limit_brl, changed_at) "
            "VALUES (:owner, :month, :provider, :name, :revision, :amount, :changed_at)"
        ), values)
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, detail="Limite alterado em outra sessão") from None
    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(503, detail="Orçamento indisponível") from None
    return {"revision": revision, "limit_brl": str(amount)}

from datetime import date
from decimal import Decimal
from typing import Optional

from fastapi import APIRouter, Query, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import and_, case, or_, func

from backend.api.dependencies.legacy_financial import require_certified_legacy_financial_scope
from backend.application.services.local_ledger_scope import CertifiedLedgerScope
from backend.api.dependencies.auth import get_current_user
from backend.application.dtos.user_response_dto import UserResponseDTO
from backend.domains.pierre.models import Transaction
from backend.domains.pierre.monetary import LedgerMoneyResolver
from backend.domains.pierre.owned_categories import category_label, owned_labels

router = APIRouter(tags=["Pierre Installments"], prefix="/installments")


class ObservedInstallmentOut(BaseModel):
    """One observed transaction, not a purchase or certified future obligation."""

    provider: str
    external_id: str
    account_provider: str
    account_external_id: str
    account_name: str | None
    description: str
    description_source: str
    category_provider: str | None
    category_name: str | None
    category_display_name: str | None
    category_source: str
    date: str
    transaction_status: str
    installment_number: int | None
    total_installments: int | None
    metadata_status: str
    original_amount: str
    original_currency: str | None
    brl_amount: str | None
    money_status: str
    money_reason: str | None


_METADATA_STATES = {"COMPLETE", "INCOMPLETE", "INCONSISTENT"}


def _metadata_status(number: int | None, total: int | None) -> str:
    if number is None or total is None:
        return "INCOMPLETE"
    return "COMPLETE" if 1 <= number <= total else "INCONSISTENT"


def _coverage(numerator: int, denominator: int) -> dict:
    return {"numerator": numerator, "denominator": denominator,
            "percent": format((Decimal(numerator) * 100 / Decimal(denominator)).quantize(Decimal("0.01")), "f")
            if denominator else None}


@router.get("/observed")
def get_observed_installments(
    start_date: date | None = None,
    end_date: date | None = None,
    account_provider: str | None = None,
    account_external_id: str | None = None,
    q: str | None = None,
    metadata_status: str | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    current_user: UserResponseDTO = Depends(get_current_user),
    scope: CertifiedLedgerScope = Depends(require_certified_legacy_financial_scope),
):
    """Certified local RAW installment metadata; never derives purchase debt."""
    if start_date and end_date and start_date > end_date:
        raise HTTPException(422, detail="Invalid date range")
    if metadata_status is not None and metadata_status not in _METADATA_STATES:
        raise HTTPException(422, detail="Invalid metadata status")
    search = (q or "").strip()
    if len(search) > 120:
        raise HTTPException(422, detail="Search exceeds 120 characters")
    if (account_provider is None) != (account_external_id is None):
        raise HTTPException(422, detail="Account requires provider and external_id")
    if account_provider is not None and (account_provider, account_external_id) not in {
        (account.provider, account.external_id) for account in scope.certificate.accounts
    }:
        raise HTTPException(403, detail="Account outside certified scope")

    query = scope.db.query(Transaction).filter(or_(
        Transaction.installment_number.is_not(None),
        Transaction.total_installments.is_not(None),
    ))
    if account_provider is not None:
        query = query.filter(Transaction.account_provider == account_provider,
                             Transaction.account_external_id == account_external_id)
    if start_date is not None:
        query = query.filter(func.date(Transaction.date) >= start_date.isoformat())
    if end_date is not None:
        query = query.filter(func.date(Transaction.date) <= end_date.isoformat())
    if search:
        literal_search = search.lower().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        query = query.filter(func.lower(Transaction.effective_description).like(
            f"%{literal_search}%", escape="\\"))
    complete_expr = and_(Transaction.installment_number.is_not(None),
                         Transaction.total_installments.is_not(None),
                         Transaction.installment_number >= 1,
                         Transaction.installment_number <= Transaction.total_installments)
    incomplete_expr = or_(Transaction.installment_number.is_(None),
                          Transaction.total_installments.is_(None))
    status_expr = case((incomplete_expr, "INCOMPLETE"), (complete_expr, "COMPLETE"),
                       else_="INCONSISTENT")
    if metadata_status is not None:
        query = query.filter(status_expr == metadata_status)

    resolver = LedgerMoneyResolver(scope.certificate.accounts)
    # Coverage uses the entire filtered set. Only non-BRL rows need Python's
    # governed money resolver; native BRL is admissible without extra_json.
    total, complete_count = query.with_entities(
        func.count(), func.coalesce(func.sum(case((status_expr == "COMPLETE", 1), else_=0)), 0)
    ).one()
    insufficient_money_count = 0
    for candidate in query.filter(or_(Transaction.currency != "BRL", Transaction.currency.is_(None))).yield_per(500):
        insufficient_money_count += resolver.resolve(candidate).brl_amount is None
    rows = query.order_by(Transaction.date.desc(), Transaction.provider,
                          Transaction.external_id).offset((page - 1) * page_size).limit(page_size).all()
    account_names = {(account.provider, account.external_id): account.name
                     for account in scope.certificate.accounts}
    labels = scope.db.info.get("owned_category_labels") or owned_labels(scope.db, current_user.id)
    items = []
    for row in rows:
        money = resolver.resolve(row)
        number, count = row.installment_number, row.total_installments
        row_metadata_status = _metadata_status(number, count)
        category_provider = row.custom_category_provider or (row.provider if row.category else None)
        category_name = row.custom_category_name or row.category
        items.append(ObservedInstallmentOut(
            provider=row.provider, external_id=row.external_id,
            account_provider=row.account_provider, account_external_id=row.account_external_id,
            account_name=account_names.get((row.account_provider, row.account_external_id)),
            description=row.effective_description,
            description_source="USER_OVERRIDE" if row.custom_description is not None else "OBSERVED",
            category_provider=category_provider, category_name=category_name,
            category_display_name=(category_label(category_provider, category_name, labels)
                                   if category_provider is not None else None),
            category_source="USER_OVERRIDE" if row.custom_category_provider is not None else "OBSERVED",
            date=row.date.isoformat(),
            transaction_status=row.status, installment_number=number,
            total_installments=count, metadata_status=row_metadata_status,
            original_amount=format(money.original_amount, "f"),
            original_currency=money.original_currency,
            brl_amount=format(money.brl_amount, "f") if money.brl_amount is not None else None,
            money_status=money.status, money_reason=money.reason,
        ).model_dump())
    return {"source": "GOVERNED_PIERRE_TRANSACTIONS",
            "state": "OBSERVED" if total else "NO_OBSERVATIONS",
            "coverage": "OBSERVED_ONLY",
            "purchase_grouping_available": False,
            "purchase_grouping_reason": "ORIGINAL_PURCHASE_ID_NOT_PRESERVED",
            "future_obligations_available": False, "items": items, "total": total,
            "filtered_summary": {
                "complete_metadata_count": complete_count,
                "insufficient_brl_evidence_count": insufficient_money_count,
                "metadata_coverage": _coverage(complete_count, total),
                "brl_evidence_coverage": _coverage(total - insufficient_money_count, total),
                "filters_applied": [name for name, active in (
                    ("start_date", start_date is not None), ("end_date", end_date is not None),
                    ("account", account_provider is not None), ("q", bool(search)),
                    ("metadata_status", metadata_status is not None)) if active],
            },
            "page": page, "page_size": page_size}

@router.get("")
async def get_installments(
    start_date: Optional[str] = Query(None, description="YYYY-MM-DD"),
    end_date: Optional[str] = Query(None, description="YYYY-MM-DD"),
    current_user: UserResponseDTO = Depends(get_current_user),
    scope: CertifiedLedgerScope = Depends(require_certified_legacy_financial_scope),
):
    # Provider-global aggregates are not demonstrably limited to the reviewed
    # account set. Keep the proxy closed until that payload contract is approved.
    raise HTTPException(
        status_code=403,
        detail={"code": "INSTALLMENTS_SCOPE_UNCERTIFIED"},
    )

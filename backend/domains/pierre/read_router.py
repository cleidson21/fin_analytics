"""
Sprint 2 — Read Models
Expõe os dados persistidos no SQLite para o Frontend.
Nenhuma regra de negócio. Apenas leitura.
"""
from fastapi import APIRouter, Depends
from pydantic import BaseModel
from typing import List, Literal, Optional
from datetime import datetime
from decimal import Decimal

from backend.api.dependencies.legacy_financial import require_certified_legacy_financial_scope
from backend.application.services.local_ledger_scope import CertifiedLedgerScope
from backend.domains.pierre.service import (
    AccountService,
    TransactionService,
    CategoryService,
)
from backend.database.session import SessionLocal
from backend.domains.pierre.models import Account, Category, Transaction
from backend.domains.pierre.customization import CustomizationOut
from backend.domains.pierre.monetary import IncompatibleCurrency, LedgerMoney, LedgerMoneyResolver
from backend.domains.pierre.owned_categories import OWN_PROVIDER, category_label, owned_labels

router = APIRouter(
    tags=["Read Models"],
    dependencies=[Depends(require_certified_legacy_financial_scope)],
)


# ──────────────────────────── Response Schemas ──────────────────────────────

class AccountOut(BaseModel):
    provider: str
    external_id: str
    name: str
    type: str
    subtype: Optional[str] = None
    bank: Optional[str] = None
    connector: Optional[str] = None

    class Config:
        from_attributes = True


class TransactionOut(BaseModel):
    provider: str
    external_id: str
    account_external_id: str
    account_provider: str
    description: str
    original_description: Optional[str] = None
    category: Optional[str] = None
    original_category: Optional[str] = None
    amount: Decimal
    currency: str | None
    date: datetime
    status: str
    type: str
    merchant_name: Optional[str] = None
    manual_transaction: bool
    monetary: LedgerMoney | None = None
    customization: CustomizationOut | None = None

    class Config:
        from_attributes = True


class CategoryOut(BaseModel):
    provider: str
    name: str
    display_name: str | None = None
    origin: Literal["EXTERNAL", "OWNED"] = "EXTERNAL"
    archived: bool = False
    revision: int | None = None
    normalized_name: Optional[str] = None
    transaction_count: int = 0

    class Config:
        from_attributes = True


class DashboardOut(BaseModel):
    total_accounts: int
    total_categories: int
    total_transactions: int
    total_amount: Decimal | None
    currency_status: Literal["BRL", "INCOMPATIBLE_CURRENCY"]
    provisional: bool


# ──────────────────────────────── Endpoints ─────────────────────────────────

@router.get("/accounts", response_model=List[AccountOut])
def list_accounts(scope: CertifiedLedgerScope = Depends(require_certified_legacy_financial_scope)):
    return [AccountOut.model_validate(row) for row in scope.db.query(Account).all()]


@router.get("/transactions", response_model=List[TransactionOut])
def list_transactions(scope: CertifiedLedgerScope = Depends(require_certified_legacy_financial_scope)):
    money = LedgerMoneyResolver(scope.certificate.accounts)
    return [
        TransactionOut.model_validate(row).model_copy(update={
            "monetary": money.resolve(row), "customization": CustomizationOut.from_transaction(row),
        })
        for row in scope.db.query(Transaction).all()
    ]


@router.get("/categories", response_model=List[CategoryOut])
def list_categories(scope: CertifiedLedgerScope = Depends(require_certified_legacy_financial_scope)):
    from sqlalchemy import func
    # Categories are RAW labels, not account FKs; both historical Pierre writers
    # used the same private label catalog even when their provider casing differed.
    counts = {name: count for name, count in scope.db.query(
        Transaction.category, func.count()
    ).group_by(Transaction.category).all()}
    own_counts = {(provider, name): count for provider, name, count in scope.db.query(
        Transaction.custom_category_provider, Transaction.custom_category_name, func.count()
    ).filter(Transaction.custom_category_provider == OWN_PROVIDER)
        .group_by(Transaction.custom_category_provider, Transaction.custom_category_name).all()}
    labels = owned_labels(scope.db, scope.certificate.user_id)
    return [CategoryOut.model_validate(row).model_copy(update={
        "transaction_count": own_counts.get((row.provider, row.name), 0) if row.provider == OWN_PROVIDER
                             else counts.get(row.name, 0),
        "display_name": category_label(row.provider, row.name, labels),
        "origin": "OWNED" if row.provider == OWN_PROVIDER else "EXTERNAL",
        "archived": bool(labels[row.name]["archived"]) if row.provider == OWN_PROVIDER else False,
        "revision": labels[row.name]["revision"] if row.provider == OWN_PROVIDER else None,
    }) for row in scope.db.query(Category).all()
        if row.provider != OWN_PROVIDER or row.name in labels]


@router.get("/dashboard", response_model=DashboardOut)
def dashboard_summary(scope: CertifiedLedgerScope = Depends(require_certified_legacy_financial_scope)):
    accounts = scope.db.query(Account).all()
    categories = scope.db.query(Category).all()

    transactions = scope.db.query(Transaction).all()
    total = LedgerMoneyResolver(scope.certificate.accounts).total(transactions, absolute=False)

    return DashboardOut(
        total_accounts=len(accounts),
        total_categories=len(categories),
        total_transactions=len(transactions),
        total_amount=total.value,
        currency_status=IncompatibleCurrency.code if total.value is None else "BRL",
        provisional=total.provisional,
    )


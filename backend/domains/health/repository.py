from collections import defaultdict
from datetime import datetime

from sqlalchemy.orm import Session

from backend.domains.pierre.models import Transaction
from backend.domains.pierre.monetary import BrlTotal, LedgerMoneyResolver


class HealthFinancialQuery:
    """Read classified contributions by transaction date in the existing local ledger."""

    def __init__(self, money: LedgerMoneyResolver | None = None, *, include_customizations=False):
        self._money = money or LedgerMoneyResolver()
        self._include_customizations = include_customizations

    def _rows(self, db: Session, start_date: datetime, end_date: datetime, *, expenses_only=False):
        kinds = ("SAIDA",) if expenses_only else ("ENTRADA", "SAIDA")
        category = Transaction.effective_category if expenses_only and self._include_customizations else Transaction.category
        return db.query(
            Transaction.economic_classification, Transaction.date, category.label("category"),
            Transaction.custom_category_provider, Transaction.custom_category_name, Transaction.provider,
            Transaction.currency, Transaction.amount, Transaction.status, Transaction.extra_json,
            Transaction.account_provider, Transaction.account_external_id,
        ).filter(
            Transaction.governance_status == "CLASSIFIED",
            Transaction.economic_classification.in_(kinds),
            Transaction.date >= start_date,
            Transaction.date < end_date,
        ).yield_per(500)

    def get_cashflow(self, db: Session, start_date: datetime, end_date: datetime) -> dict:
        totals = defaultdict(BrlTotal)
        has_contributions = False
        for tx in self._rows(db, start_date, end_date):
            has_contributions = True
            totals[tx.economic_classification].add(self._money.resolve(tx))
        income, expense = totals["ENTRADA"], totals["SAIDA"]
        return {"income_total": income.value, "expense_total": expense.value,
                "provisional": income.provisional or expense.provisional,
                "has_contributions": has_contributions}

    def get_monthly_totals(self, db: Session, start_date: datetime, end_date: datetime) -> list[dict]:
        months = defaultdict(lambda: defaultdict(BrlTotal))
        for tx in self._rows(db, start_date, end_date):
            months[tx.date.strftime("%Y-%m")][tx.economic_classification].add(self._money.resolve(tx))
        return [
            {"month": month, "income": totals["ENTRADA"].value, "expense": totals["SAIDA"].value,
             "income_provisional": totals["ENTRADA"].provisional,
             "expense_provisional": totals["SAIDA"].provisional}
            for month, totals in sorted(months.items())
        ]

    def get_category_expenses(self, db: Session, start_date: datetime, end_date: datetime) -> list[dict]:
        from backend.domains.pierre.owned_categories import category_label
        by_category = defaultdict(BrlTotal)
        for tx in self._rows(db, start_date, end_date, expenses_only=True):
            key = ((tx.custom_category_provider or tx.provider, tx.custom_category_name or tx.category)
                   if self._include_customizations else (tx.provider, tx.category))
            by_category[key].add(self._money.resolve(tx))
        ordered = sorted(by_category.items(), key=lambda item: (
            item[1].value is None, -(item[1].value or 0), item[0][0], item[0][1] or "",
        ))
        labels = db.info.get("owned_category_labels", {})
        return [
            {"category": ((category_label(provider, name, labels) or "Uncategorized")
                          + (" · própria" if provider == "finanalytics" else "")),
             "expense_total": total.value, "provisional": total.provisional}
            for (provider, name), total in ordered
        ]

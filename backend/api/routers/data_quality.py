"""Monthly, source-scoped quality facts over the certified governed ledger."""
from datetime import date
import calendar

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select, text

from backend.api.dependencies.auth import get_current_user
from backend.api.dependencies.legacy_financial import require_certified_legacy_financial_scope
from backend.application.dtos.user_response_dto import UserResponseDTO
from backend.application.services.local_ledger_scope import CertifiedLedgerScope, PIERRE_NAMESPACES
from backend.domains.pierre.data_quality import RULES, evaluate_transactions, summarize
from backend.domains.pierre.models import Transaction
from backend.domains.pierre.monetary import LedgerMoneyResolver
from backend.application.services.monthly_completeness import read_monthly_completeness

router = APIRouter(prefix="/governance/data-quality", tags=["Governance Data Quality"])


@router.get("/completeness/{month}")
def monthly_completeness(month: str, source: str | None = None,
                         current_user: UserResponseDTO = Depends(get_current_user),
                         scope: CertifiedLedgerScope = Depends(require_certified_legacy_financial_scope)):
    if (len(month) != 7 or month[4] != "-" or not month[:4].isdigit() or not month[5:].isdigit()
            or not 1 <= int(month[5:]) <= 12 or not 2000 <= int(month[:4]) <= date.today().year):
        raise HTTPException(422, detail="Competência inválida")
    if source is not None and source not in PIERRE_NAMESPACES:
        raise HTTPException(422, detail="Origem inválida")
    return read_monthly_completeness(scope.db, scope.certificate, [month],
                                     current_month=date.today().strftime("%Y-%m"), source=source)[month]


@router.get("/monthly/{month}")
def monthly_data_quality(
    month: str,
    source: str | None = None,
    transaction_type: str | None = None,
    result: str | None = None,
    rule_id: str | None = None,
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=100, ge=1, le=200),
    current_user: UserResponseDTO = Depends(get_current_user),
    scope: CertifiedLedgerScope = Depends(require_certified_legacy_financial_scope),
):
    if (len(month) != 7 or month[4] != "-" or not month[:4].isdigit()
            or not month[5:].isdigit() or not 1 <= int(month[5:]) <= 12):
        raise HTTPException(422, detail="Competência inválida")
    year, number = int(month[:4]), int(month[5:])
    if year < 2000 or year > date.today().year:
        raise HTTPException(422, detail="Competência inválida")
    if source is not None and source not in PIERRE_NAMESPACES:
        raise HTTPException(422, detail="Origem inválida")
    if rule_id is not None and rule_id not in RULES:
        raise HTTPException(422, detail="Regra inválida")
    if result is not None and result not in {"VALID", "ATTENTION", "INCONSISTENT", "INDETERMINATE", "NOT_APPLICABLE"}:
        raise HTTPException(422, detail="Resultado inválido")
    start = f"{year:04d}-{number:02d}-01"
    end = f"{year + 1:04d}-01-01" if number == 12 else f"{year:04d}-{number + 1:02d}-01"
    # Pierre migrations contain both date-only and datetime text; raw ISO bounds
    # retain both without a function over every stored date.
    query = select(Transaction).where(text("transactions.date >= :start AND transactions.date < :end"),
                                       Transaction.provider.in_(PIERRE_NAMESPACES))
    if source is not None:
        query = query.where(Transaction.provider == source)
    transactions = scope.db.execute(query.order_by(Transaction.date, Transaction.provider,
                                                    Transaction.external_id),
                                    {"start": start, "end": end}).scalars().all()
    money = LedgerMoneyResolver(scope.certificate.accounts)
    accounts = {(item.provider, item.external_id) for item in scope.certificate.accounts}
    rows = evaluate_transactions(transactions, money=money, account_keys=accounts, today=date.today())
    summary = summarize(rows, month=month, source=source)
    summary["available_sources"] = sorted({row["provider"] for row in rows})
    summary["available_types"] = sorted({row["type"] for row in rows})
    summary["current_month_partial"] = (year == date.today().year and number == date.today().month
                                          and date.today().day < calendar.monthrange(year, number)[1])
    filtered = [row for row in rows if
                (transaction_type is None or row["type"] == transaction_type)
                and (rule_id is None or (result is None or row["rules"][rule_id]["state"] == result))
                and (result is None or (row["rules"][rule_id]["state"] == result if rule_id else
                                         any(value["state"] == result for value in row["rules"].values())))]
    summary["filtered_transactions"] = len(filtered)
    summary["rows"] = filtered[offset:offset + limit]
    summary["offset"] = offset
    summary["limit"] = limit
    return summary

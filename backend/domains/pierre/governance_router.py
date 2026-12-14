"""
governance_router.py — Sprint 2.8: Endpoints de Governança Financeira

Endpoints:
  GET  /api/v1/governance/transactions              — lista com filtros
  GET  /api/v1/governance/transactions/{prov}/{ext} — detalhe completo
  PATCH /api/v1/governance/transactions/{prov}/{ext}/classify — classificar
  PATCH /api/v1/governance/transactions/{prov}/{ext}/customization — personalizar
  GET  /api/v1/governance/transactions/{prov}/{ext}/history   — audit log
  POST /api/v1/governance/transactions/{prov}/{ext}/rollback/{audit_id} — rollback
  GET  /api/v1/governance/summary                  — totais para Controle Financeiro
"""

import json
from datetime import date, datetime
from decimal import Decimal
from typing import Optional, List, Any, Dict, Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, field_validator
from sqlalchemy import and_, tuple_

from backend.database.session import SessionLocal
from backend.domains.pierre.repository import (
    TransactionRepository,
    GovernanceRepository,
    GovernedFinancialQuery,
    CustomizationConflict,
)
from backend.domains.pierre.models import Transaction, GovernanceAuditLog, Account, Category
from backend.domains.pierre.customization import CustomizationOut, CustomizationPatch
from backend.api.dependencies.auth import get_current_user
from backend.api.dependencies.legacy_financial import require_certified_legacy_financial_scope
from backend.application.services.local_ledger_scope import CertifiedLedgerScope, LedgerScopeDenied, PIERRE_NAMESPACES
from backend.domains.pierre.owned_categories import OWN_PROVIDER, category_label, owned_labels
from backend.domains.pierre.monetary import LedgerMoney, LedgerMoneyResolver
from backend.application.dtos.user_response_dto import UserResponseDTO

router = APIRouter(prefix="/governance", tags=["Governance"])


# ==========================================================================
# SCHEMAS DE RESPOSTA
# ==========================================================================

class RawDataOut(BaseModel):
    """Dados originais da API — readonly."""
    provider: str
    external_id: str
    account_external_id: str
    account_provider: str
    account_name: Optional[str] = None       # nome legível da conta (ex: Nubank)
    description: str
    original_description: Optional[str] = None
    category: Optional[str] = None
    original_category: Optional[str] = None
    amount: float
    currency: str | None
    date: str
    status: str
    type: str
    merchant_name: Optional[str] = None
    bill_id: Optional[str] = None
    installment_number: Optional[int] = None
    total_installments: Optional[int] = None
    receiver_name: Optional[str] = None
    payer_name: Optional[str] = None
    monetary: LedgerMoney


class GovernanceDataOut(BaseModel):
    """Estado atual de governança — editável pelo usuário."""
    governance_status: str          # PENDING | CLASSIFIED
    economic_classification: Optional[str] = None  # ENTRADA | SAIDA | IGNORAR | None
    investment_name: Optional[str] = None
    notes: Optional[str] = None
    governed_at: Optional[str] = None


class AuditEventOut(BaseModel):
    """Evento de auditoria no histórico de governança."""
    id: int
    provider: Optional[str] = None
    external_id: Optional[str] = None
    action: str                    # CREATE_CLASSIFICATION | UPDATE_CLASSIFICATION | ROLLBACK
    before_json: Optional[Dict[str, Any]] = None
    after_json: Optional[Dict[str, Any]] = None
    changed_at: str
    changed_by: Optional[str] = None
    reason: Optional[str] = None
    transaction_description: Optional[str] = None


class TransactionGovernanceOut(BaseModel):
    """Transação com dados RAW + governança para a tabela de governança."""
    raw: RawDataOut
    governance: GovernanceDataOut
    customization: CustomizationOut


class TransactionDetailOut(TransactionGovernanceOut):
    """Detalhe completo: RAW + governança + histórico de eventos."""
    history: List[AuditEventOut]
    history_available: bool


class OperationalTransactionOut(BaseModel):
    """Compact list fact; RAW, editing fields and audit stay in the detail route."""
    provider: str
    external_id: str
    account_provider: str
    account_external_id: str
    account_name: str | None
    date: str
    description: str
    description_source: Literal["OBSERVED", "USER_OVERRIDE"]
    category_provider: str | None
    category_name: str | None
    category_display_name: str | None
    category_source: Literal["OBSERVED", "USER_OVERRIDE"]
    governance_status: str
    economic_classification: str | None
    transaction_status: str
    transaction_type: str
    original_amount: str
    original_currency: str | None
    brl_amount: str | None
    money_status: Literal["REPORTED", "PROVISIONAL", "UNAVAILABLE"]
    money_source: str | None
    money_reason: str | None


class ClassifyRequest(BaseModel):
    """
    Payload para classificação manual de uma transação.
    Nunca aceita governance_status, provider ou external_id — esses são imutáveis ou controlados internamente.
    """
    economic_classification: str   # ENTRADA | SAIDA | IGNORAR
    investment_name: Optional[str] = None
    notes: Optional[str] = None
    reason: Optional[str] = None

    @field_validator('economic_classification')
    @classmethod
    def validate_classification(cls, v: str) -> str:
        allowed = {'ENTRADA', 'SAIDA', 'IGNORAR'}
        if v not in allowed:
            raise ValueError(f"economic_classification deve ser um de: {allowed}")
        return v


class SummaryOut(BaseModel):
    """Totais financeiros baseados em governança — para Controle Financeiro."""
    total_entrada: float | None
    total_saida: float | None
    resultado: float | None
    currency_status: Literal["BRL", "INCOMPATIBLE_CURRENCY"]
    provisional: bool
    pending_count: int
    classified_count: int
    ignored_count: int


# ==========================================================================
# HELPERS
# ==========================================================================

def _tx_to_raw(tx: Transaction, money: LedgerMoneyResolver, account_name: Optional[str] = None) -> RawDataOut:
    return RawDataOut(
        provider=tx.provider,
        external_id=tx.external_id,
        account_external_id=tx.account_external_id or "",
        account_provider=tx.account_provider,
        account_name=account_name,
        description=tx.description,
        original_description=tx.original_description,
        category=tx.category,
        original_category=tx.original_category,
        amount=float(tx.amount or 0),
        currency=tx.currency or None,
        date=tx.date.isoformat() if tx.date else "",
        status=tx.status or "",
        type=tx.type or "",
        merchant_name=tx.merchant_name,
        bill_id=tx.bill_id,
        installment_number=tx.installment_number,
        total_installments=tx.total_installments,
        receiver_name=tx.receiver_name,
        payer_name=tx.payer_name,
        monetary=money.resolve(tx),
    )


def _tx_to_operational(tx: Transaction, money: LedgerMoneyResolver,
                       account_name: str | None, labels: dict[str, dict]) -> OperationalTransactionOut:
    resolved = money.resolve(tx)
    provider = tx.custom_category_provider or (tx.provider if tx.category else None)
    name = tx.custom_category_name or tx.category
    return OperationalTransactionOut(
        provider=tx.provider, external_id=tx.external_id,
        account_provider=tx.account_provider, account_external_id=tx.account_external_id,
        account_name=account_name, date=tx.date.isoformat() if tx.date else "",
        description=tx.effective_description,
        description_source="USER_OVERRIDE" if tx.custom_description is not None else "OBSERVED",
        category_provider=provider, category_name=name,
        category_display_name=category_label(provider, name, labels) if provider else None,
        category_source="USER_OVERRIDE" if tx.custom_category_provider is not None else "OBSERVED",
        governance_status=tx.governance_status or "PENDING",
        economic_classification=tx.economic_classification,
        transaction_status=tx.status or "", transaction_type=tx.type or "",
        original_amount=format(resolved.original_amount, "f"),
        original_currency=resolved.original_currency or None,
        brl_amount=format(resolved.brl_amount, "f") if resolved.brl_amount is not None else None,
        money_status=resolved.status, money_source=resolved.source, money_reason=resolved.reason,
    )


def _tx_to_gov(tx: Transaction) -> GovernanceDataOut:
    return GovernanceDataOut(
        governance_status=tx.governance_status or "PENDING",
        economic_classification=tx.economic_classification,
        investment_name=tx.investment_name,
        notes=tx.notes,
        governed_at=tx.governed_at.isoformat() if tx.governed_at else None,
    )


def _audit_to_out(ev: GovernanceAuditLog) -> AuditEventOut:
    return AuditEventOut(
        id=ev.id,
        provider=ev.provider,
        external_id=ev.external_id,
        action=ev.action,
        before_json=json.loads(ev.before_json) if ev.before_json else None,
        after_json=json.loads(ev.after_json) if ev.after_json else None,
        changed_at=ev.changed_at.isoformat() if ev.changed_at else "",
        changed_by=ev.changed_by,
        reason=ev.reason,
    )


# ==========================================================================
# ENDPOINTS
# ==========================================================================

@router.get("/transactions", response_model=Dict[str, Any])
def list_transactions(
    governance_status: Optional[str] = Query(None, description="PENDING | CLASSIFIED"),
    economic_classification: Optional[str] = Query(None, description="ENTRADA | SAIDA | IGNORAR"),
    account_external_id: Optional[str] = Query(None),
    account_provider: Optional[str] = Query(None),
    category: Optional[str] = Query(None),
    effective_category: Optional[str] = Query(None),
    q: Optional[str] = Query(None, max_length=200),
    start_date: Optional[date] = Query(None, description="YYYY-MM-DD — usa transactions.date"),
    end_date: Optional[date] = Query(None, description="YYYY-MM-DD — usa transactions.date"),
    sort_dir: str = Query("desc", description="asc | desc"),
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    view: Literal["full", "operational"] = Query("full"),
    current_user: UserResponseDTO = Depends(get_current_user),
    scope: CertifiedLedgerScope = Depends(require_certified_legacy_financial_scope),
):
    """
    A visão full mantém o contrato existente. A visão operational entrega apenas
    fatos de listagem; o detalhe RAW/auditoria continua na rota individual.
    Filtro de período usa transactions.date (data da API), não governed_at.
    """
    tx_repo = TransactionRepository()
    db = scope.db
    if start_date and end_date and start_date > end_date:
        raise HTTPException(status_code=422, detail="Intervalo de datas inválido")
    try:
        items, total = tx_repo.list_with_governance(
            db,
            governance_status=governance_status,
            economic_classification=economic_classification,
            account_external_id=account_external_id,
            account_provider=account_provider,
            category=category,
            effective_category=effective_category,
            search=q,
            start_date=start_date.isoformat() if start_date else None,
            end_date=end_date.isoformat() if end_date else None,
            sort_dir=sort_dir,
            page=page,
            page_size=page_size,
        )

        # Busca nomes das contas em batch para evitar N+1 queries
        account_ids = {(tx.account_provider, tx.account_external_id) for tx in items}
        account_names = {
            (provider, external_id): name
            for provider, external_id, name in db.query(Account.provider, Account.external_id, Account.name)
            .filter(tuple_(Account.provider, Account.external_id).in_(account_ids))
        } if account_ids else {}

        money = LedgerMoneyResolver(scope.certificate.accounts)
        if view == "operational":
            labels = owned_labels(db, current_user.id)
            result = [_tx_to_operational(
                tx, money, account_names.get((tx.account_provider, tx.account_external_id)), labels)
                for tx in items]
        else:
            result = [
                TransactionGovernanceOut(
                    raw=_tx_to_raw(tx, money, account_names.get((tx.account_provider, tx.account_external_id))),
                    governance=_tx_to_gov(tx), customization=CustomizationOut.from_transaction(tx),
                )
                for tx in items
            ]
        db.expunge_all()
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from None
    finally:
        db.close()

    return {
        "items": [r.model_dump() for r in result],
        "total": total,
        "page": page,
        "page_size": page_size,
    }


@router.get("/transactions/{provider}/{external_id}", response_model=TransactionDetailOut)
def get_transaction_detail(
    provider: str,
    external_id: str,
    current_user: UserResponseDTO = Depends(get_current_user),
    scope: CertifiedLedgerScope = Depends(require_certified_legacy_financial_scope),
):
    """
    Detalhe completo de uma transação: dados RAW + governança + histórico de eventos de auditoria.
    """
    tx_repo = TransactionRepository()
    gov_repo = GovernanceRepository()

    db = scope.db
    try:
        tx = tx_repo.get_by_external_id(db, provider, external_id)
        if not tx:
            raise HTTPException(status_code=404, detail="Transação não encontrada")

        can_read_history = "history" in scope.certificate.capabilities
        history = (gov_repo.get_audit_log(db, provider, external_id, include_customizations=True)
                   if can_read_history else [])
        account_name = next((account.name for account in scope.certificate.accounts
                             if (account.provider, account.external_id) ==
                             (tx.account_provider, tx.account_external_id)), None)
        raw = _tx_to_raw(tx, LedgerMoneyResolver(scope.certificate.accounts), account_name)
        gov = _tx_to_gov(tx)
        customization = CustomizationOut.from_transaction(tx)
        hist_out = [_audit_to_out(ev) for ev in history]
        db.expunge_all()
    finally:
        db.close()

    return TransactionDetailOut(raw=raw, governance=gov, customization=customization,
                                history=hist_out, history_available=can_read_history)


@router.patch("/transactions/{provider}/{external_id}/customization", response_model=TransactionGovernanceOut)
def customize_transaction(
    provider: str,
    external_id: str,
    payload: CustomizationPatch,
    scope: CertifiedLedgerScope = Depends(require_certified_legacy_financial_scope),
):
    db = scope.db
    try:
        scope.begin_write("governance.write")
        repo = TransactionRepository()
        tx = repo.get_by_external_id(db, provider, external_id)
        accounts = {(account.provider, account.external_id) for account in scope.certificate.accounts}
        if (tx is None or tx.provider not in PIERRE_NAMESPACES
                or (tx.account_provider, tx.account_external_id) not in accounts):
            raise HTTPException(404, detail="Transação não encontrada")

        changes = {}
        if "custom_description" in payload.model_fields_set:
            changes["custom_description"] = payload.custom_description
        if "custom_category" in payload.model_fields_set:
            category = payload.custom_category
            if category is not None and (category.provider not in PIERRE_NAMESPACES | {OWN_PROVIDER}
                                           or db.get(Category, (category.provider, category.name)) is None
                                           or (category.provider == OWN_PROVIDER and
                                               (category.name not in owned_labels(db, scope.certificate.user_id)
                                                or owned_labels(db, scope.certificate.user_id)[category.name]["archived"]))):
                raise HTTPException(422, detail="Categoria indisponível")
            changes.update(custom_category_provider=category.provider if category else None,
                           custom_category_name=category.name if category else None)

        repo.customize(db, tx, payload.expected_revision, changes, actor=str(scope.certificate.user_id))
        db.flush()
        scope.revalidate("governance.write")
        response = TransactionGovernanceOut(
            raw=_tx_to_raw(tx, LedgerMoneyResolver(scope.certificate.accounts)),
            governance=_tx_to_gov(tx), customization=CustomizationOut.from_transaction(tx),
        )
        db.commit()
        return response
    except CustomizationConflict:
        db.rollback()
        raise HTTPException(409, detail="A personalização foi alterada em outra sessão") from None
    except (HTTPException, LedgerScopeDenied):
        db.rollback()
        raise
    except Exception:
        db.rollback()
        raise HTTPException(500, detail="Personalização não concluída; alterações revertidas") from None


@router.patch("/transactions/{provider}/{external_id}/classify", response_model=TransactionGovernanceOut)
def classify_transaction(
    provider: str,
    external_id: str,
    payload: ClassifyRequest,
    current_user: UserResponseDTO = Depends(get_current_user),
    scope: CertifiedLedgerScope = Depends(require_certified_legacy_financial_scope),
):
    """
    Classifica manualmente uma transação.

    ATÔMICO: altera governança e insere audit_log em uma única transação de banco.
    Se qualquer operação falhar, nenhuma é aplicada.

    Valores válidos: economic_classification = ENTRADA | SAIDA | IGNORAR
    """
    tx_repo = TransactionRepository()

    db = scope.db
    try:
        scope.begin_write("governance.write")
        tx = tx_repo.classify(
            db,
            provider=provider,
            external_id=external_id,
            economic_classification=payload.economic_classification,
            investment_name=payload.investment_name,
            notes=payload.notes,
            reason=payload.reason,
            changed_by=str(scope.certificate.user_id),
        )
        db.flush()
        scope.revalidate("governance.write")
        db.commit()
        result = TransactionGovernanceOut(
            raw=_tx_to_raw(tx, LedgerMoneyResolver(scope.certificate.accounts)), governance=_tx_to_gov(tx),
            customization=CustomizationOut.from_transaction(tx),
        )
        db.expunge_all()
    except LedgerScopeDenied:
        db.rollback()
        raise
    except ValueError as e:
        db.rollback()
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail="Classificação não concluída; alterações revertidas") from None
    finally:
        db.close()

    return result


@router.get("/transactions/{provider}/{external_id}/history", response_model=List[AuditEventOut])
def get_history(
    provider: str,
    external_id: str,
    current_user: UserResponseDTO = Depends(get_current_user),
    scope: CertifiedLedgerScope = Depends(require_certified_legacy_financial_scope),
):
    """
    Histórico completo de eventos de governança para uma transação.
    Cada evento contém: action, before_json, after_json, changed_at, reason.

    A UI deve apresentar cada evento como: 'Restaurar estado ANTES desta mudança'.
    Não usar numeração de versão — pode ser confusa quando ROLLBACKs são intercalados.
    """
    gov_repo = GovernanceRepository()
    db = scope.db
    try:
        if TransactionRepository().get_by_external_id(db, provider, external_id) is None:
            raise HTTPException(status_code=404, detail="Transação não encontrada")
        events = gov_repo.get_audit_log(db, provider, external_id)
        result = [_audit_to_out(ev) for ev in events]
        db.expunge_all()
    finally:
        db.close()
    return result


@router.post("/transactions/{provider}/{external_id}/rollback/{audit_id}", response_model=TransactionGovernanceOut)
def rollback_to_event(
    provider: str,
    external_id: str,
    audit_id: int,
    reason: Optional[str] = Query(None),
    current_user: UserResponseDTO = Depends(get_current_user),
    scope: CertifiedLedgerScope = Depends(require_certified_legacy_financial_scope),
):
    """
    Restaura o estado de governança para o snapshot 'before_json' do evento especificado.
    ATÔMICO: restaura governança + insere audit_log action=ROLLBACK em uma única transação.
    """
    gov_repo = GovernanceRepository()

    db = scope.db
    try:
        scope.begin_write("governance.write")
        tx = gov_repo.rollback_to_event(
            db,
            provider=provider,
            external_id=external_id,
            audit_id=audit_id,
            reason=reason,
            changed_by=str(scope.certificate.user_id),
        )
        db.flush()
        scope.revalidate("governance.write")
        db.commit()
        result = TransactionGovernanceOut(
            raw=_tx_to_raw(tx, LedgerMoneyResolver(scope.certificate.accounts)), governance=_tx_to_gov(tx),
            customization=CustomizationOut.from_transaction(tx),
        )
        db.expunge_all()
    except LedgerScopeDenied:
        db.rollback()
        raise
    except ValueError as e:
        db.rollback()
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail="Rollback não concluído; alterações revertidas") from None
    finally:
        db.close()

    return result


@router.get("/summary", response_model=SummaryOut)
def get_financial_summary(
    start_date: Optional[date] = Query(None, description="YYYY-MM-DD — usa transactions.date"),
    end_date: Optional[date] = Query(None, description="YYYY-MM-DD — usa transactions.date"),
    economic_classification: Optional[str] = Query(None, description="ENTRADA | SAIDA | IGNORAR — filtra os totais"),
    category: Optional[str] = Query(None, description="Nome da categoria RAW"),
    effective_category: Optional[str] = Query(None),
    q: Optional[str] = Query(None, max_length=200),
    account_external_id: Optional[str] = Query(None),
    account_provider: Optional[str] = Query(None),
    current_user: UserResponseDTO = Depends(get_current_user),
    scope: CertifiedLedgerScope = Depends(require_certified_legacy_financial_scope),
):
    """
    Totais financeiros baseados em classificações governadas.

    Suporta os mesmos filtros da listagem para que os KPIs reflitam
    exatamente o subconjunto de transações visíveis na tela.

    pending_count sempre reflete o período completo (sem filtro de tipo/categoria).
    """
    query = GovernedFinancialQuery(LedgerMoneyResolver(scope.certificate.accounts))
    db = scope.db
    if start_date and end_date and start_date > end_date:
        raise HTTPException(status_code=422, detail="Intervalo de datas inválido")
    try:
        summary = query.get_summary(
            db,
            start_date=start_date.isoformat() if start_date else None,
            end_date=end_date.isoformat() if end_date else None,
            economic_classification=economic_classification,
            category=category,
            effective_category=effective_category,
            search=q,
            account_external_id=account_external_id,
            account_provider=account_provider,
        )
        db.expunge_all()
    except ValueError as error:
        raise HTTPException(422, detail=str(error)) from None
    finally:
        db.close()
    return SummaryOut(**summary)


@router.get("/audit-log", response_model=List[AuditEventOut])
def get_global_audit_log(
    limit: int = Query(100, ge=1, le=500, description="Máximo de eventos a retornar"),
    offset: int = Query(0, ge=0),
    action: Optional[str] = Query(None, description="Filtrar por ação: CREATE_CLASSIFICATION, UPDATE_CLASSIFICATION, ROLLBACK"),
    provider: Optional[str] = Query(None, description="Filtrar por provedor"),
    external_id: Optional[str] = Query(None),
    current_user: UserResponseDTO = Depends(get_current_user),
    scope: CertifiedLedgerScope = Depends(require_certified_legacy_financial_scope),
):
    """
    Histórico global de eventos de governança (governance_audit_log).

    Retorna os eventos mais recentes de todas as transações, ordenados por data decrescente.
    Use action= para filtrar por tipo de evento.
    Use provider= para filtrar por provedor (ex: pierre).

    IMPORTANTE: Este endpoint expõe o audit_log de GOVERNANÇA (classificações, rollbacks).
    Não confundir com logs de importação — esses são um conceito separado.
    """
    db = scope.db
    try:
        q = db.query(GovernanceAuditLog, Transaction.description).outerjoin(
            Transaction, and_(GovernanceAuditLog.provider == Transaction.provider,
                              GovernanceAuditLog.external_id == Transaction.external_id))
        if action:
            q = q.filter(GovernanceAuditLog.action == action.upper())
        if provider:
            q = q.filter(GovernanceAuditLog.provider == provider)
        if external_id:
            q = q.filter(GovernanceAuditLog.external_id == external_id)
        events = q.order_by(GovernanceAuditLog.changed_at.desc(),
                            GovernanceAuditLog.id.desc()).offset(offset).limit(limit).all()
        result = [_audit_to_out(ev).model_copy(update={"transaction_description": description})
                  for ev, description in events]
        db.expunge_all()
    finally:
        db.close()
    return result

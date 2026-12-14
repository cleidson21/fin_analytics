"""
repository.py — Sprint 2.8: Camada de Governança Financeira Manual

Separação explícita entre camadas:
  IDENTITY_FIELDS   — imutáveis por qualquer operação
  ALLOWED_RAW_FIELDS — atualizáveis pelo upsert de sync
  GOVERNANCE_FIELDS  — jamais tocados pela API

Regras:
  1. upsert(): INSERT para nova transação (PENDING) | UPDATE RAW para existente (preserva governança)
  2. classify(): atômico — UPDATE governança + INSERT audit_log em uma única transação de banco
  3. rollback_to_event(): atômico — restaura before_json + INSERT audit ROLLBACK
  4. GovernedFinancialQuery: centralizador único de cálculos financeiros (sem WHERE espalhado)
"""

import calendar
import json
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from typing import List, Optional, Dict, Any
import unicodedata

from sqlalchemy import String, and_, cast, func, or_, select, update
from sqlalchemy.orm import Session
from sqlalchemy.dialects.sqlite import insert

from backend.domains.pierre.models import (
    Account,
    Transaction,
    Category,
    SyncState,
    SyncHistory,
    GovernanceAuditLog,
)
from backend.domains.pierre.monetary import BrlTotal, IncompatibleCurrency, LedgerMoneyResolver


def _filter_account(db, q, account_external_id, account_provider):
    if account_external_id:
        if account_provider is None:
            candidates = db.query(Account.provider).filter(Account.external_id == account_external_id).all()
            if len(candidates) != 1:
                raise ValueError("Account filter requires an exact provider and external_id")
            account_provider = candidates[0][0]
        q = q.filter(Transaction.account_provider == account_provider,
                     Transaction.account_external_id == account_external_id)
    elif account_provider is not None:
        raise ValueError("Account filter requires an exact provider and external_id")
    return q


def _search_text(value: str) -> str:
    return ''.join(c for c in unicodedata.normalize('NFD', value.casefold())
                   if not unicodedata.combining(c)).strip()


def _filter_transaction_labels(db, query, category, effective_category, search):
    if category is not None and effective_category is not None:
        raise ValueError("Use um filtro de categoria por vez")
    if category:
        query = query.filter(Transaction.category == category)
    if effective_category is not None:
        matching_owned = [key for key, row in db.info.get("owned_category_labels", {}).items()
                          if row["display_name"] == effective_category]
        predicate = Transaction.effective_category == effective_category
        if matching_owned:
            predicate = or_(predicate, Transaction.custom_category_name.in_(matching_owned))
        query = query.filter(predicate)
    if search and (term := _search_text(search)):
        connection = db.connection().connection.driver_connection
        connection.create_function('pierre_search_text', 1, _search_text, deterministic=True)
        combined = func.concat_ws(
            ' ', Transaction.effective_description, Transaction.effective_category,
            Transaction.economic_classification, Transaction.type,
            func.substr(cast(Transaction.date, String), 1, 10),
        )
        names = db.info.get("certified_account_names")
        if names is None:
            names = db.query(Account.provider, Account.external_id, Account.name).all()
        matching_accounts = [and_(Transaction.account_provider == provider,
                                  Transaction.account_external_id == external_id)
                             for provider, external_id, name in names
                             if term in _search_text(name or external_id)]
        matching_owned = [key for key, row in db.info.get("owned_category_labels", {}).items()
                          if term in _search_text(row["display_name"])]
        predicate = func.instr(func.pierre_search_text(combined), term) > 0
        if matching_owned:
            predicate = or_(predicate, Transaction.custom_category_name.in_(matching_owned))
        if matching_accounts:
            predicate = or_(predicate, *matching_accounts)
        query = query.filter(predicate)
    return query


def _balance(income: Decimal | None, expense: Decimal | None) -> Decimal | None:
    return income - expense if income is not None and expense is not None else None


def _legacy_number(value: Decimal | None) -> float | None:
    # Keep the existing JSON number representation after Decimal arithmetic.
    return float(value) if value is not None else None


def _monthly_delta(current: Decimal | None, previous: Decimal | None) -> Decimal | None:
    if current is None or previous is None:
        return None
    if previous == 0:
        return None if current != 0 else Decimal("0")
    return round((current - previous) / abs(previous) * 100, 1)


# ==========================================================================
# SEPARAÇÃO EXPLÍCITA DE CAMPOS — não é convenção implícita
# ==========================================================================

# Identidade da transação — jamais alterada por nenhuma operação
IDENTITY_FIELDS = frozenset({
    'provider',      # quem originou a transação (ex: 'pierre')
    'external_id',   # ID único emitido pela API
})

# Dados da API — atualizáveis pelo upsert de sync
# account_provider/account_external_id são atributos de conta, não identidade da transação.
# A API pode corrigi-los legitimamente (ex: reatribuição de conta no Open Finance).
ALLOWED_RAW_FIELDS = frozenset({
    'account_provider', 'account_external_id',
    'description', 'original_description',
    'category', 'original_category',
    'amount', 'currency', 'date', 'status', 'type',
    'merchant_name', 'bill_id',
    'installment_number', 'total_installments',
    'purchase_date', 'receiver_name', 'payer_name',
    'manual_transaction', 'extra_json',
})

# Governança — propriedade do usuário; jamais aparecem no payload da API
GOVERNANCE_FIELDS = frozenset({
    'governance_status',
    'economic_classification',
    'investment_name',
    'notes',
    'governed_at',
    'custom_description',
    'custom_category_provider',
    'custom_category_name',
    'customization_revision',
})

CUSTOMIZATION_ACTION = 'UPDATE_CUSTOMIZATION'
CLASSIFICATION_ACTIONS = ('CREATE_CLASSIFICATION', 'UPDATE_CLASSIFICATION', 'ROLLBACK')


class CustomizationConflict(Exception):
    """The supplied customization revision is no longer current."""


def _governance_snapshot(tx: Transaction) -> dict:
    """Captura o estado atual de governança de uma transação como dict."""
    return {
        'governance_status': tx.governance_status,
        'economic_classification': tx.economic_classification,
        'investment_name': tx.investment_name,
        'notes': tx.notes,
        'governed_at': tx.governed_at.isoformat() if tx.governed_at else None,
    }


# ==========================================================================
# ACCOUNT REPOSITORY
# ==========================================================================

class AccountRepository:
    def upsert(self, db: Session, account_data: dict) -> Account:
        stmt = insert(Account).values(**account_data)
        update_dict = {
            field: stmt.excluded[field]
            for field in account_data
            if field not in {"provider", "external_id"}
        }
        if update_dict:
            stmt = stmt.on_conflict_do_update(
                index_elements=['provider', 'external_id'],
                set_=update_dict
            )
        else:
            stmt = stmt.on_conflict_do_nothing(index_elements=['provider', 'external_id'])
        db.execute(stmt)
        return db.get(Account, (account_data["provider"], account_data["external_id"]), populate_existing=True)

    def get_by_external_id(self, db: Session, provider: str, external_id: str) -> Optional[Account]:
        return db.query(Account).filter(
            Account.provider == provider,
            Account.external_id == external_id
        ).first()

    def list_all(self, db: Session) -> List[Account]:
        return db.query(Account).all()


# ==========================================================================
# TRANSACTION REPOSITORY
# ==========================================================================

class TransactionRepository:
    """
    Regra fundamental do upsert:

    Nova transação (external_id não existe):
      → INSERT com todos os campos RAW + governance_status='PENDING'

    Transação existente (external_id já existe):
      → UPDATE apenas ALLOWED_RAW_FIELDS
      → PRESERVA governance_status, economic_classification e todos os campos de governança
    """

    _NOT_LOADED = object()

    def upsert(self, db: Session, transaction_data: dict,
               *, preloaded: Transaction | None | object = _NOT_LOADED) -> Transaction:
        provider = transaction_data['provider']
        external_id = transaction_data['external_id']

        existing = (self.get_by_external_id(db, provider, external_id)
                    if preloaded is self._NOT_LOADED else preloaded)

        if existing:
            # Transação existente: atualizar somente campos RAW permitidos
            # Governança é intocável neste caminho
            raw_update = {
                k: v for k, v in transaction_data.items()
                if k in ALLOWED_RAW_FIELDS
            }
            for field, value in raw_update.items():
                setattr(existing, field, value)
            # Nota: não tocar em governance_status, economic_classification, etc.
            return existing
        else:
            # Nova transação: inserir com todos os campos + governance PENDING
            safe_data = {
                k: v for k, v in transaction_data.items()
                if k not in GOVERNANCE_FIELDS  # governança não vem da API
            }
            tx = Transaction(**safe_data)
            tx.governance_status = 'PENDING'
            tx.economic_classification = None
            tx.investment_name = None
            tx.notes = None
            tx.governed_at = None
            db.add(tx)
            return tx

    def get_by_external_id(self, db: Session, provider: str, external_id: str) -> Optional[Transaction]:
        return db.query(Transaction).filter(
            Transaction.provider == provider,
            Transaction.external_id == external_id
        ).first()

    def list_all(self, db: Session) -> List[Transaction]:
        return db.query(Transaction).all()

    def classify(
        self,
        db: Session,
        provider: str,
        external_id: str,
        economic_classification: str,
        investment_name: Optional[str] = None,
        notes: Optional[str] = None,
        reason: Optional[str] = None,
        changed_by: Optional[str] = None,
    ) -> Transaction:
        """
        Altera a classificação econômica de uma transação.

        ATÔMICO: UPDATE de governança + INSERT de audit_log em uma única transação de banco.
        Se qualquer operação falhar, nenhuma é aplicada.

        Valores válidos para economic_classification: ENTRADA | SAIDA | IGNORAR
        """
        tx = self.get_by_external_id(db, provider, external_id)
        if not tx:
            raise ValueError(f"Transação não encontrada: {provider}/{external_id}")

        # Capturar estado anterior para o audit log
        before = _governance_snapshot(tx)
        if before == {
            "governance_status": "CLASSIFIED",
            "economic_classification": economic_classification,
            "investment_name": investment_name,
            "notes": notes,
            "governed_at": before.get("governed_at"),
        }:
            return tx

        # Determinar tipo de ação
        if tx.governance_status == 'PENDING':
            action = 'CREATE_CLASSIFICATION'
        else:
            action = 'UPDATE_CLASSIFICATION'

        # Aplicar nova governança
        tx.governance_status = 'CLASSIFIED'
        tx.economic_classification = economic_classification
        tx.investment_name = investment_name
        tx.notes = notes
        tx.governed_at = datetime.utcnow()

        # Capturar estado posterior
        after = _governance_snapshot(tx)

        # Inserir registro de auditoria (INSERT-only, imutável)
        audit = GovernanceAuditLog(
            provider=provider,
            external_id=external_id,
            action=action,
            before_json=json.dumps(before, ensure_ascii=False),
            after_json=json.dumps(after, ensure_ascii=False),
            changed_at=datetime.utcnow(),
            changed_by=changed_by,
            reason=reason,
        )
        db.add(audit)

        # Ambos (UPDATE tx + INSERT audit) serão commitados ou revertidos juntos
        # pelo contexto de transação do chamador (with db.begin() no router)
        return tx

    def list_with_governance(
        self,
        db: Session,
        governance_status: Optional[str] = None,
        economic_classification: Optional[str] = None,
        account_external_id: Optional[str] = None,
        account_provider: Optional[str] = None,
        category: Optional[str] = None,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        sort_dir: str = "desc",
        page: int = 1,
        page_size: int = 50,
        effective_category: Optional[str] = None,
        search: Optional[str] = None,
    ) -> tuple[List[Transaction], int]:
        """Lista transações com filtros de governança. Usa transactions.date para período."""
        q = db.query(Transaction)

        if governance_status:
            q = q.filter(Transaction.governance_status == governance_status)
        if economic_classification:
            q = q.filter(Transaction.economic_classification == economic_classification)
        q = _filter_account(db, q, account_external_id, account_provider)
        q = _filter_transaction_labels(db, q, category, effective_category, search)
        if start_date:
            q = q.filter(Transaction.date >= start_date)
        if end_date and end_date != date.max.isoformat():
            q = q.filter(Transaction.date < (date.fromisoformat(end_date) + timedelta(days=1)).isoformat())

        total = q.count()
        date_order = Transaction.date.asc() if sort_dir.lower() == "asc" else Transaction.date.desc()
        items = q.order_by(date_order, Transaction.provider, Transaction.external_id).offset(
            (page - 1) * page_size
        ).limit(page_size).all()
        return items, total

    def customize(self, db: Session, tx: Transaction, expected_revision: int, proposed: dict, *, actor: str):
        if tx.customization_revision != expected_revision:
            raise CustomizationConflict()
        changes = {field: value for field, value in proposed.items() if getattr(tx, field) != value}
        if not changes:
            return

        def snapshot(fields, revision):
            state = {"revision": revision,
                     "source": "USER_OVERRIDE" if any(value is not None for value in fields.values()) else "RAW"}
            if "custom_description" in changes:
                state["custom_description"] = fields["custom_description"]
            if {"custom_category_provider", "custom_category_name"} & changes.keys():
                state["custom_category"] = (
                    {"provider": fields["custom_category_provider"], "name": fields["custom_category_name"]}
                    if fields["custom_category_provider"] is not None else None
                )
            return state

        before = snapshot({field: getattr(tx, field) for field in proposed}, expected_revision)
        revision = expected_revision + 1
        result = db.execute(update(Transaction).where(
            Transaction.provider == tx.provider,
            Transaction.external_id == tx.external_id,
            Transaction.customization_revision == expected_revision,
        ).values(**changes, customization_revision=revision))
        if result.rowcount != 1:
            raise CustomizationConflict()
        db.add(GovernanceAuditLog(
            provider=tx.provider, external_id=tx.external_id, action=CUSTOMIZATION_ACTION,
            before_json=json.dumps(before, ensure_ascii=False),
            after_json=json.dumps(snapshot(proposed, revision), ensure_ascii=False),
            changed_at=datetime.now(timezone.utc).replace(tzinfo=None), changed_by=actor,
        ))


# ==========================================================================
# GOVERNANCE REPOSITORY
# ==========================================================================

class GovernanceRepository:
    """
    Gerencia o audit log e operações de rollback de governança.

    Todas as operações que alteram governança são atômicas:
    UPDATE transactions + INSERT governance_audit_log em uma transação de banco.
    """

    def get_audit_log(
        self,
        db: Session,
        provider: str,
        external_id: str,
        *,
        include_customizations: bool = True,
    ) -> List[GovernanceAuditLog]:
        """Retorna histórico de eventos de governança ordenado do mais recente ao mais antigo."""
        query = db.query(GovernanceAuditLog).filter(
            GovernanceAuditLog.provider == provider,
            GovernanceAuditLog.external_id == external_id,
        )
        if not include_customizations:
            query = query.filter(GovernanceAuditLog.action.in_(CLASSIFICATION_ACTIONS))
        return query.order_by(GovernanceAuditLog.changed_at.desc(), GovernanceAuditLog.id.desc()).all()

    def rollback_to_event(
        self,
        db: Session,
        provider: str,
        external_id: str,
        audit_id: int,
        reason: Optional[str] = None,
        changed_by: Optional[str] = None,
    ) -> Transaction:
        """
        Restaura o estado de governança para o snapshot 'before_json' do evento especificado.

        Semântica: "voltar para o estado que existia ANTES desta mudança ocorrer."

        ATÔMICO: restaura governança + insere audit_log action=ROLLBACK em uma transação.
        O rollback em si também fica registrado no audit log para rastreabilidade completa.
        """
        # Buscar o evento de auditoria referenciado
        audit_event = db.query(GovernanceAuditLog).filter(
            GovernanceAuditLog.id == audit_id,
            GovernanceAuditLog.provider == provider,
            GovernanceAuditLog.external_id == external_id,
            GovernanceAuditLog.action.in_(CLASSIFICATION_ACTIONS),
        ).first()

        if not audit_event:
            raise ValueError(f"Evento de auditoria {audit_id} não encontrado para {provider}/{external_id}")

        # Buscar transação atual
        tx_repo = TransactionRepository()
        tx = tx_repo.get_by_external_id(db, provider, external_id)
        if not tx:
            raise ValueError(f"Transação não encontrada: {provider}/{external_id}")

        # Capturar estado atual (será o 'before' do evento de rollback)
        current_state = _governance_snapshot(tx)

        # Determinar estado a restaurar (before_json do evento referenciado)
        if audit_event.before_json:
            restore_state = json.loads(audit_event.before_json)
        else:
            # O evento referenciado era a primeira classificação; restaurar PENDING
            restore_state = {
                'governance_status': 'PENDING',
                'economic_classification': None,
                'investment_name': None,
                'notes': None,
                'governed_at': None,
            }

        # Aplicar estado restaurado na transação
        tx.governance_status = restore_state.get('governance_status', 'PENDING')
        tx.economic_classification = restore_state.get('economic_classification')
        tx.investment_name = restore_state.get('investment_name')
        tx.notes = restore_state.get('notes')
        restored_at = restore_state.get('governed_at')
        tx.governed_at = datetime.fromisoformat(restored_at) if restored_at else None
        persisted_state = _governance_snapshot(tx)

        # Registrar o rollback no audit log (INSERT-only — rastreabilidade completa)
        rollback_audit = GovernanceAuditLog(
            provider=provider,
            external_id=external_id,
            action='ROLLBACK',
            before_json=json.dumps(current_state, ensure_ascii=False),
            after_json=json.dumps(persisted_state, ensure_ascii=False),
            changed_at=datetime.utcnow(),
            changed_by=changed_by,
            reason=reason or f"Rollback do evento #{audit_id}",
        )
        db.add(rollback_audit)

        return tx


# ==========================================================================
# GOVERNED FINANCIAL QUERY — camada única de leitura financeira
# ==========================================================================

class GovernedFinancialQuery:
    """
    Centralizador único para cálculos financeiros baseados em governança.

    Regras:
      - Somente transações com governance_status = 'CLASSIFIED' entram nos totais.
      - PENDING não contabiliza (mas é incluído no pending_count).
      - IGNORAR é uma decisão válida — excluída dos totais, não do histórico.
      - Período filtrado por transactions.date (data da API), não governed_at.
      - amount mantém o valor RAW original; a classificação determina o sinal econômico.
    """

    def __init__(self, money: LedgerMoneyResolver | None = None):
        self._money = money or LedgerMoneyResolver()

    def _cashflow(self, transactions: list[Transaction]) -> tuple[BrlTotal, BrlTotal]:
        return tuple(
            self._money.total(tx for tx in transactions if tx.economic_classification == kind)
            for kind in ("ENTRADA", "SAIDA")
        )

    def get_monthly_observed_cashflow(self, db: Session, month: str) -> dict:
        """Decimal cashflow from governed entries; an empty month stays unknown."""
        rows = self._classified_month(db, month).all()
        if not rows:
            return {"income_brl": None, "expense_brl": None, "transaction_count": 0,
                    "provisional": False, "coverage": "NO_CLASSIFIED_RECORDS"}
        income, expense = self._cashflow(rows)
        has_income = any(row.economic_classification == "ENTRADA" for row in rows)
        has_expense = any(row.economic_classification == "SAIDA" for row in rows)
        return {"income_brl": str(income.value) if has_income and income.value is not None else None,
                "expense_brl": str(expense.value) if has_expense and expense.value is not None else None,
                "transaction_count": len(rows),
                "provisional": income.provisional or expense.provisional,
                "coverage": "GOVERNED_RECORDS_ONLY; MONTH_COMPLETENESS_UNVERIFIED"}

    def get_summary(
        self,
        db: Session,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        economic_classification: Optional[str] = None,
        category: Optional[str] = None,
        account_external_id: Optional[str] = None,
        account_provider: Optional[str] = None,
        effective_category: Optional[str] = None,
        search: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Retorna totais financeiros e contagem de pendências.

        Filtros suportados:
          - start_date / end_date  : período (transactions.date)
          - economic_classification: ENTRADA | SAIDA | IGNORAR
          - category               : nome da categoria RAW

        pending_count é sempre calculado sem filtro de tipo/categoria
        para que o aviso de pendências reflita o período completo.
        """
        base_q = _filter_account(db, db.query(Transaction), account_external_id, account_provider)
        if start_date:
            base_q = base_q.filter(Transaction.date >= start_date)
        if end_date and end_date != date.max.isoformat():
            base_q = base_q.filter(Transaction.date < (date.fromisoformat(end_date) + timedelta(days=1)).isoformat())

        # pending_count: sem filtro de tipo para o aviso global do período
        pending_count = base_q.filter(Transaction.governance_status == 'PENDING').count()

        # Totais: aplica filtros adicionais
        classified_q = base_q.filter(Transaction.governance_status == 'CLASSIFIED')
        if economic_classification:
            classified_q = classified_q.filter(
                Transaction.economic_classification == economic_classification
            )
        classified_q = _filter_transaction_labels(db, classified_q, category, effective_category, search)

        classified_tx = classified_q.all()

        income, expense = self._cashflow(classified_tx)
        return {
            "total_entrada": _legacy_number(income.value),
            "total_saida": _legacy_number(expense.value),
            "resultado": _legacy_number(_balance(income.value, expense.value)),
            "currency_status": IncompatibleCurrency.code if None in (income.value, expense.value) else "BRL",
            "provisional": income.provisional or expense.provisional,
            "pending_count": pending_count,
            "classified_count": len(classified_tx),
            "ignored_count": sum(tx.economic_classification == "IGNORAR" for tx in classified_tx),
        }

    def get_monthly_kpis(self, db: Session, month: str) -> Dict[str, Any]:
        def totals(ym: str):
            rows = self._classified_month(db, ym).all()
            next_index = int(ym[:4]) * 12 + int(ym[5:7])
            next_month = f"{next_index // 12}-{next_index % 12 + 1:02d}"
            pending_count = db.query(Transaction).filter(
                Transaction.governance_status == "PENDING",
                Transaction.date >= f"{ym}-01", Transaction.date < f"{next_month}-01",
            ).count()
            has_flow = any(row.economic_classification in {"ENTRADA", "SAIDA"} for row in rows)
            income, expense = self._cashflow(rows) if has_flow else (BrlTotal(None), BrlTotal(None))
            balance = _balance(income.value, expense.value)
            state = ("CLASSIFICATION_PENDING" if not has_flow and pending_count else
                     "NO_CLASSIFIED_RECORDS" if not rows else
                     "NO_ELIGIBLE_CASHFLOW" if not has_flow else
                     "OBSERVED_WITH_PENDING" if pending_count else "OBSERVED_PARTIAL")
            return (income, expense, BrlTotal(balance, balance is not None and (income.provisional or expense.provisional)),
                    {"state": state, "classified_count": len(rows), "pending_count": pending_count})

        current = totals(month)
        previous = totals(self._previous_month(month))

        def kpi(cur: BrlTotal, prev: BrlTotal):
            return {
                "current": _legacy_number(cur.value),
                "previous": _legacy_number(prev.value),
                "delta_pct": _legacy_number(_monthly_delta(cur.value, prev.value)),
                "provisional": cur.provisional or prev.provisional,
            }

        balance = kpi(current[2], previous[2])
        return {
            "month": month,
            "currency_status": IncompatibleCurrency.code if any(
                value.value is None for period in (current, previous) if period[3]["state"] in
                {"OBSERVED_PARTIAL", "OBSERVED_WITH_PENDING"} for value in period[:3]) else "BRL",
            "coverage": {"current": current[3], "previous": previous[3]},
            "receitas": kpi(current[0], previous[0]),
            "despesas": kpi(current[1], previous[1]),
            "saldo_liquido": balance,
            # The certified Pierre ledger covers cash flow, not consolidated assets and liabilities.
            "patrimonio": {"current": None, "previous": None, "delta_pct": None, "provisional": False},
        }

    @staticmethod
    def _previous_month(month: str) -> str:
        index = int(month[:4]) * 12 + int(month[5:7]) - 2
        return f"{index // 12}-{index % 12 + 1:02d}"

    @staticmethod
    def _classified_month(db: Session, month: str):
        next_index = int(month[:4]) * 12 + int(month[5:7])
        next_month = f"{next_index // 12}-{next_index % 12 + 1:02d}"
        return db.query(Transaction).filter(
            Transaction.governance_status == "CLASSIFIED",
            Transaction.date >= f"{month}-01",
            Transaction.date < f"{next_month}-01",
        )

    def _expenses(self, db: Session, month: str) -> List[Transaction]:
        return self._classified_month(db, month).filter(Transaction.economic_classification == "SAIDA").all()

    def _daily_totals(self, transactions: List[Transaction]) -> tuple[dict[int, Decimal] | None, bool]:
        result: dict[int, BrlTotal] = defaultdict(BrlTotal)
        for tx in transactions:
            total = result[tx.date.day]
            total.add(self._money.resolve(tx))
            if total.value is None:
                return None, False
        return {day: total.value for day, total in result.items()}, any(total.provisional for total in result.values())

    def get_pacing_data(self, db: Session, month: str) -> Dict[str, Any]:
        previous_month = self._previous_month(month)
        days = calendar.monthrange(int(month[:4]), int(month[5:7]))[1]
        current, current_provisional = self._daily_totals(self._expenses(db, month))
        previous, previous_provisional = self._daily_totals(self._expenses(db, previous_month))
        current_total = sum(current.values(), Decimal(0)) if current is not None else None
        previous_total = sum(previous.values(), Decimal(0)) if previous is not None else None
        delta = _monthly_delta(current_total, previous_total)

        return {
            "current_month": month,
            "previous_month": previous_month,
            "currency_status": IncompatibleCurrency.code if delta is None else "BRL",
            "provisional": current_provisional or previous_provisional,
            "current_expenses": _legacy_number(current_total),
            "previous_expenses": _legacy_number(previous_total),
            "delta_percentage": _legacy_number(delta),
            "trend": None if delta is None else "up" if delta > 0 else "down" if delta < 0 else "stable",
            "severity": None if delta is None else "high" if delta > 20 else "medium" if delta > 5 else "low",
            "message": None if delta is None else ("Gastos acima do mês anterior" if delta > 0 else
                                                       "Gastos abaixo do mês anterior" if delta < 0 else
                                                       "Gastos iguais ao mês anterior"),
            "daily_data": [
                {
                    "date": f"{month}-{day:02d}",
                    "current_amount": _legacy_number(current.get(day, Decimal(0))) if current is not None else None,
                    "previous_amount": _legacy_number(previous.get(day, Decimal(0))) if previous is not None else None,
                }
                for day in range(1, days + 1)
            ],
        }

    def get_heatmap_data(self, db: Session, month: str) -> List[Dict[str, Any]]:
        days = calendar.monthrange(int(month[:4]), int(month[5:7]))[1]
        by_day, provisional = self._daily_totals(self._expenses(db, month))
        if by_day is None:
            raise IncompatibleCurrency()
        peak = max(by_day.values(), default=Decimal(0))

        result = []
        for day in range(1, days + 1):
            amount = by_day.get(day, Decimal(0))
            result.append({
                "date": f"{month}-{day:02d}",
                "amount": str(round(amount.normalize(), 2)) if amount else "0",
                "intensity": float(round(amount / peak, 4)) if peak > 0 else 0,
                "provisional": provisional,
            })
        return result

    def get_categories_breakdown(self, db: Session, month: str) -> List[Dict[str, Any]]:
        from backend.domains.pierre.owned_categories import category_label
        totals: dict[tuple[str, str | None], BrlTotal] = defaultdict(BrlTotal)
        for tx in self._expenses(db, month):
            key = (tx.custom_category_provider or tx.provider, tx.custom_category_name or tx.category)
            total = totals[key]
            total.add(self._money.resolve(tx))
            if total.value is None:
                raise IncompatibleCurrency()
        ordered = sorted(totals.items(), key=lambda item: (-item[1].value, item[0][0], item[0][1] or ""))
        labels = db.info.get("owned_category_labels", {})
        return [
            {"category": ((category_label(provider, name, labels) or "Uncategorized")
                          + (" · própria" if provider == "finanalytics" else "")),
             "category_provider": provider, "category_name": name,
             "total": float(total.value),
             "provisional": total.provisional}
            for (provider, name), total in ordered
        ]

# ==========================================================================
# CATEGORY REPOSITORY
# ==========================================================================

class CategoryRepository:
    def insert_if_not_exists(self, db: Session, category_data: dict) -> Category:
        stmt = insert(Category).values(**category_data)
        stmt = stmt.on_conflict_do_nothing(index_elements=['provider', 'name'])
        db.execute(stmt)
        return db.query(Category).filter(
            Category.provider == category_data['provider'],
            Category.name == category_data['name']
        ).first()

    def list_all(self, db: Session) -> List[Category]:
        return db.query(Category).all()


# ==========================================================================
# SYNC REPOSITORY
# ==========================================================================

class SyncRepository:
    def update_state(self, db: Session, state_data: dict) -> SyncState:
        stmt = insert(SyncState).values(**state_data)
        update_dict = {c.name: c for c in stmt.excluded if c.name != 'provider'}
        if update_dict:
            stmt = stmt.on_conflict_do_update(index_elements=['provider'], set_=update_dict)
        else:
            stmt = stmt.on_conflict_do_nothing(index_elements=['provider'])
        db.execute(stmt)
        return self.get_state(db, state_data['provider'])

    def get_state(self, db: Session, provider: str) -> Optional[SyncState]:
        return db.query(SyncState).filter(SyncState.provider == provider).first()

    def create_history(self, db: Session, history_data: dict) -> SyncHistory:
        history = SyncHistory(**history_data)
        db.add(history)
        db.flush()
        return history

    def list_history(self, db: Session, provider: str) -> List[SyncHistory]:
        return db.query(SyncHistory).filter(SyncHistory.provider == provider).all()

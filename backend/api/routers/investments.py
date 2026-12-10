from typing import Dict, Any, List
from fastapi import APIRouter, Depends, Query, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from sqlalchemy import func
from datetime import datetime, timedelta
from decimal import Decimal
import json
from datetime import timezone
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from backend.api.dependencies.legacy_financial import require_certified_legacy_financial_scope
from backend.application.services.local_ledger_scope import CertifiedLedgerScope
from backend.domains.wealth.desired_allocation import ASSET_CLASSES, validate_desired_allocation
from backend.domains.wealth.manual_allocation_simulation import simulate_declared_allocation

from backend.api.dependencies.auth import get_current_user
from backend.api.dependencies.database import get_db_session
from backend.application.dtos.user_response_dto import UserResponseDTO
from backend.infrastructure.persistence.models.wealth.portfolio_snapshot import PortfolioSnapshotModel

router = APIRouter(prefix="/investments", tags=["Investments"])


class DesiredClassInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    asset_class: str
    percent: str


class DesiredAllocationInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    expected_revision: int = Field(ge=0)
    classes: list[DesiredClassInput]


class DeclaredContributionInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    asset_class: str
    amount: str


class ManualAllocationSimulationInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    portfolio_total: str | None = None
    contribution_total: str
    current: list[DesiredClassInput] = Field(default_factory=list)
    current_amounts: list[DeclaredContributionInput] = Field(default_factory=list)
    desired: list[DesiredClassInput]
    contributions: list[DeclaredContributionInput]
    excluded_classes: list[str] = Field(default_factory=list)


@router.post("/allocation/manual-simulation")
def manual_allocation_simulation(body: ManualAllocationSimulationInput,
                                 current_user: UserResponseDTO = Depends(get_current_user)):
    # No portfolio read, persistence, provider call or financial ownership inference.
    try:
        return simulate_declared_allocation(
            portfolio_total=body.portfolio_total, contribution_total=body.contribution_total,
            current=[item.model_dump() for item in body.current],
            current_amounts=[item.model_dump() for item in body.current_amounts],
            desired=[item.model_dump() for item in body.desired],
            contributions=[item.model_dump() for item in body.contributions],
            excluded_classes=body.excluded_classes)
    except ValueError as error:
        raise HTTPException(422, detail={"code": str(error)}) from None


@router.get("/allocation/manual-simulation/classes")
def manual_allocation_classes(current_user: UserResponseDTO = Depends(get_current_user)):
    return {"recognized_classes": sorted(ASSET_CLASSES)}


def _desired_ready(scope: CertifiedLedgerScope) -> bool:
    return scope.db.execute(text("SELECT 1 FROM sqlite_master WHERE type='table' AND name='desired_allocations'")).scalar_one_or_none() is not None


@router.get("/desired-allocation", name="get_desired_allocation")
def get_desired_allocation(current_user: UserResponseDTO = Depends(get_current_user),
                           scope: CertifiedLedgerScope = Depends(require_certified_legacy_financial_scope)):
    if not _desired_ready(scope):
        return {"state": "PENDING_MIGRATION", "revision": 0, "classes": [], "recognized_classes": sorted(ASSET_CLASSES)}
    row = scope.db.execute(text("SELECT revision, classes_json, updated_at FROM desired_allocations WHERE user_id=:owner"),
                           {"owner": current_user.id.hex}).mappings().first()
    if row is None:
        return {"state": "NOT_DEFINED", "revision": 0, "classes": [], "recognized_classes": sorted(ASSET_CLASSES)}
    return {"state": "ACTIVE", "revision": row["revision"], "classes": json.loads(row["classes_json"]),
            "updated_at": row["updated_at"], "recognized_classes": sorted(ASSET_CLASSES)}


@router.get("/desired-allocation/revisions", name="get_desired_allocation_revisions")
def get_desired_allocation_revisions(current_user: UserResponseDTO = Depends(get_current_user),
                                     scope: CertifiedLedgerScope = Depends(require_certified_legacy_financial_scope)):
    if not _desired_ready(scope):
        return {"state": "PENDING_MIGRATION", "revisions": []}
    rows = scope.db.execute(text("SELECT revision, classes_json, changed_at FROM desired_allocation_revisions "
                                 "WHERE user_id=:owner ORDER BY revision DESC"), {"owner": current_user.id.hex}).mappings().all()
    return {"state": "AVAILABLE", "revisions": [{"revision": row["revision"],
            "classes": json.loads(row["classes_json"]), "changed_at": row["changed_at"]} for row in rows]}


@router.put("/desired-allocation", name="set_desired_allocation")
def set_desired_allocation(body: DesiredAllocationInput,
                           current_user: UserResponseDTO = Depends(get_current_user),
                           scope: CertifiedLedgerScope = Depends(require_certified_legacy_financial_scope)):
    if not _desired_ready(scope):
        raise HTTPException(503, detail={"code": "DESIRED_ALLOCATION_SCHEMA_PENDING"})
    try:
        classes = validate_desired_allocation([item.model_dump() for item in body.classes])
    except ValueError as error:
        raise HTTPException(422, detail={"code": str(error)}) from None
    owner = current_user.id.hex
    changed = datetime.now(timezone.utc).isoformat(timespec="microseconds")
    payload = json.dumps(classes, sort_keys=True, separators=(",", ":"))
    try:
        scope.begin_write("governance.write")
        if body.expected_revision == 0:
            scope.db.execute(text("INSERT INTO desired_allocations(user_id,revision,classes_json,created_at,updated_at) "
                                  "VALUES (:owner,1,:payload,:changed,:changed)"),
                             {"owner": owner, "payload": payload, "changed": changed})
            revision = 1
        else:
            revision = body.expected_revision + 1
            updated = scope.db.execute(text("UPDATE desired_allocations SET revision=:revision,classes_json=:payload,updated_at=:changed "
                                            "WHERE user_id=:owner AND revision=:prior"),
                                       {"owner": owner, "revision": revision, "payload": payload,
                                        "changed": changed, "prior": body.expected_revision})
            if updated.rowcount != 1:
                scope.db.rollback()
                raise HTTPException(409, detail={"code": "DESIRED_ALLOCATION_REVISION_CONFLICT"})
        scope.db.execute(text("INSERT INTO desired_allocation_revisions(user_id,revision,classes_json,changed_at) "
                              "VALUES (:owner,:revision,:payload,:changed)"),
                         {"owner": owner, "revision": revision, "payload": payload, "changed": changed})
        scope.db.commit()
    except IntegrityError:
        scope.db.rollback()
        raise HTTPException(409, detail={"code": "DESIRED_ALLOCATION_REVISION_CONFLICT"}) from None
    except SQLAlchemyError:
        scope.db.rollback()
        raise HTTPException(503, detail={"code": "DESIRED_ALLOCATION_WRITE_UNAVAILABLE"}) from None
    return {"state": "ACTIVE", "revision": revision, "classes": classes, "updated_at": changed}


async def _resolve_evolution_scope(session: AsyncSession, account_id: str | None) -> str | None:
    if account_id is not None:
        return account_id
    result = await session.execute(select(PortfolioSnapshotModel.account_id).distinct().limit(2))
    scopes = result.scalars().all()
    if len(scopes) > 1:
        raise HTTPException(409, detail="Há mais de um escopo de carteira. Selecione um escopo.")
    return scopes[0] if scopes else None


@router.get("/evolution/summary", response_model=Dict[str, Any])
async def get_evolution_summary(
    account_id: str = Query(None),
    current_user: UserResponseDTO = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session)
):
    """
    Retorna o resumo da evolução patrimonial para o Dashboard.
    """
    account_id = await _resolve_evolution_scope(session, account_id)
    # The latest observed month belongs to one portfolio scope.
    stmt_latest = select(PortfolioSnapshotModel).where(PortfolioSnapshotModel.account_id == account_id)
    stmt_latest = stmt_latest.order_by(PortfolioSnapshotModel.reference_month.desc()).limit(1)
    
    result_latest = await session.execute(stmt_latest)
    latest_snapshot = result_latest.scalar_one_or_none()

    if not latest_snapshot:
        return {
            "current_wealth": None,
            "reference_month": None,
            "accumulated_return_pct": None,
            "total_dividends": None,
            "total_invested": None,
            "yield_on_cost_pct": None,
            "ibov_acumulado": None,
            "cdi_acumulado": None,
            "alpha_vs_ibov": None,
            "alpha_vs_cdi": None,
        }

    # 2. Somar proventos totais e calcular "total_invested"
    # SEMÂNTICA DE TOTAL INVESTED:
    # O frontend utiliza "total_invested" como base para calcular o Yield on Cost (YOC) geral da carteira.
    # Somar apenas "compras" ignora as "vendas", distorcendo o custo da carteira.
    # A aproximação mais correta usando a tabela portfolio_snapshots é o Capital Líquido Aportado (Compras - Vendas).
    
    stmt_sums = select(
        func.sum(PortfolioSnapshotModel.proventos).label("total_dividends"),
        func.sum(PortfolioSnapshotModel.compras).label("total_compras"),
        func.sum(PortfolioSnapshotModel.vendas).label("total_vendas"),
        func.count().label("months"),
        func.count(PortfolioSnapshotModel.compras).label("months_with_purchases"),
        func.count(PortfolioSnapshotModel.vendas).label("months_with_sales"),
        func.count(PortfolioSnapshotModel.proventos).label("months_with_income"),
    )
    stmt_sums = stmt_sums.where(PortfolioSnapshotModel.account_id == account_id)
        
    result_sums = await session.execute(stmt_sums)
    sums = result_sums.fetchone()
    
    total_dividends = (float(sums.total_dividends)
                       if sums.months == sums.months_with_income else None)
    total_invested = (float(sums.total_compras - sums.total_vendas)
                      if sums.months == sums.months_with_purchases == sums.months_with_sales else None)
    yield_on_cost = None
    if sums.months == sums.months_with_purchases == sums.months_with_sales == sums.months_with_income:
        capital = sums.total_compras - sums.total_vendas
        if capital > 0:
            yield_on_cost = float(sums.total_dividends / capital * 100)

    # O backend salva pct_acumulada como decimal (0.05 para 5%).
    # O front espera um número formatado que ele mesmo não multiplica por 100 na maioria das vezes para exibição direta?
    # No history, o frontend renderiza: `${item.rentabilidade_acumulada_pct.toFixed(2)}%`
    # Então o front já espera que seja 5.0 (para 5%), e não 0.05.
    # Vamos multiplicar os valores pct por 100 para o front.
    
    def to_pct(val):
        return float(val * 100) if val is not None else None

    accumulated_return_pct = to_pct(latest_snapshot.pct_acumulada)
    ibov_acumulado = to_pct(latest_snapshot.ibov_acumulado)
    cdi_acumulado = to_pct(latest_snapshot.cdi_acumulado)

    alpha_vs_ibov = (accumulated_return_pct - ibov_acumulado
                     if accumulated_return_pct is not None and ibov_acumulado is not None else None)
    alpha_vs_cdi = (accumulated_return_pct - cdi_acumulado
                    if accumulated_return_pct is not None and cdi_acumulado is not None else None)

    return {
        "current_wealth": float(latest_snapshot.patrimonio),
        "reference_month": latest_snapshot.reference_month,
        "accumulated_return_pct": accumulated_return_pct if latest_snapshot.pct_acumulada is not None else None,
        "total_dividends": total_dividends,
        "total_invested": total_invested,
        "yield_on_cost_pct": yield_on_cost,
        "ibov_acumulado": ibov_acumulado,
        "cdi_acumulado": cdi_acumulado,
        "alpha_vs_ibov": alpha_vs_ibov,
        "alpha_vs_cdi": alpha_vs_cdi
    }

@router.get("/evolution/history", response_model=List[Dict[str, Any]])
async def get_evolution_history(
    account_id: str = Query(None),
    current_user: UserResponseDTO = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session)
):
    """
    Retorna a série histórica da evolução patrimonial e benchmarks.
    O frontend espera um array de pontos mensais ordenados cronologicamente (crescente).
    """
    account_id = await _resolve_evolution_scope(session, account_id)
    stmt = select(PortfolioSnapshotModel).where(PortfolioSnapshotModel.account_id == account_id)
        
    # Ordenar por mês crescente
    stmt = stmt.order_by(PortfolioSnapshotModel.reference_month.asc())
    
    result = await session.execute(stmt)
    rows = result.scalars().all()
    
    def to_pct(val):
        return float(val * 100) if val is not None else None

    history = []
    for row in rows:
        history.append({
            "month": row.reference_month,
            "patrimonio": str(row.patrimonio),
            "patrimonio_value": float(row.patrimonio),
            "compras": str(row.compras) if row.compras is not None else None,
            "compras_value": float(row.compras) if row.compras is not None else None,
            "vendas": str(row.vendas) if row.vendas is not None else None,
            "vendas_value": float(row.vendas) if row.vendas is not None else None,
            "proventos": str(row.proventos) if row.proventos is not None else None,
            "proventos_value": float(row.proventos) if row.proventos is not None else None,
            "rentabilidade_mensal_pct": float(row.pct_mensal * 100) if row.pct_mensal is not None else None,
            "rentabilidade_acumulada_pct": to_pct(row.pct_acumulada),
            "ibov_mensal_pct": to_pct(row.ibov_mensal),
            "ibov_acumulado_pct": to_pct(row.ibov_acumulado),
            "cdi_mensal_pct": to_pct(row.cdi_mensal),
            "cdi_acumulado_pct": to_pct(row.cdi_acumulado),
            "ipca_mensal_pct": to_pct(row.ipca_mensal),
            "ipca_acumulado_pct": to_pct(row.ipca_acumulado),
            "ifix_mensal_pct": to_pct(row.ifix_mensal),
            "ifix_acumulado_pct": to_pct(row.ifix_acumulado),
            "sp500_mensal_pct": to_pct(row.sp_mensal),
            "sp500_acumulado_pct": to_pct(row.sp_acumulado),
            "idiv_mensal_pct": to_pct(row.idiv_mensal),
            "idiv_acumulado_pct": to_pct(row.idiv_acumulado),
        })
        
    return history

from backend.infrastructure.persistence.models.wealth.position_snapshot import PositionSnapshotModel
from backend.infrastructure.persistence.models.wealth.asset import AssetModel
from backend.application.services.market_data_service import market_data_service
from backend.core.config import settings

MARKET_PRICE_CLASSES = {"STOCK", "FII", "BDR", "ETF_GLOBAL", "CRYPTO"}


@router.get("/dashboard/allocation", response_model=Dict[str, Any])
async def get_dashboard_allocation(
    account_id: str = Query(None),
    current_user: UserResponseDTO = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
    include_market: bool = True,
):
    """
    Retorna os dados de alocação de carteira (Score de diversificação e insights de risco).
    Filtra as posições pelo mês de referência mais recente que o usuário possui.
    Considera apenas quantity > 0.
    """
    # Descobrir o mês de referência mais recente
    stmt_latest_month = select(func.max(PositionSnapshotModel.reference_date))
    if account_id:
        stmt_latest_month = stmt_latest_month.where(PositionSnapshotModel.account_id == account_id)
        
    result_month = await session.execute(stmt_latest_month)
    latest_month = result_month.scalar_one_or_none()

    if not latest_month:
        return {"by_class": [], "by_asset": []}

    # Buscar as posições vigentes (quantity > 0)
    stmt = select(PositionSnapshotModel, AssetModel).join(
        AssetModel, PositionSnapshotModel.asset_id == AssetModel.id
    ).where(
        PositionSnapshotModel.reference_date == latest_month,
        PositionSnapshotModel.quantity > 0
    )
    
    if account_id:
        stmt = stmt.where(PositionSnapshotModel.account_id == account_id)
        
    result = await session.execute(stmt)
    rows = result.all()
    quotes = await market_data_service.get_quotes(
        (asset.ticker, asset.asset_class)
        for pos, asset in rows
        if pos.current_value is None and asset.asset_class in MARKET_PRICE_CLASSES
    ) if include_market and settings.YFINANCE_ENABLED else {}
    
    by_asset = []
    class_aggregation = {}
    total_market_value = 0.0
    
    # 1st pass: collect assets and total value
    for pos, asset in rows:
        qty = float(pos.quantity or 0)
        avg_p = float(pos.avg_price or 0)
        invested_value = qty * avg_p
        
        # Current Value da API governada, mantendo nulo se não houver
        market_value = float(pos.current_value) if pos.current_value is not None else None
        
        market_price = None
        price_date = None
        market_data_provider = "GOVERNANCE" if market_value is not None else None
        fetched_at = None
        fx_source_ticker = None
        has_market_value = market_value is not None

        # FASE 6 & 7: Market Data Fallback se Governança não tiver valor
        if market_value is None:
            quote = quotes.get((asset.ticker, asset.asset_class))
            if quote:
                market_price = float(quote.price)
                market_value = market_price * qty
                has_market_value = True
                market_data_provider = quote.provider
                price_date = quote.price_date.isoformat() if quote.price_date else None
                fetched_at = quote.timestamp.isoformat()
                fx_source_ticker = quote.fx_source_ticker
        
        # Para fins de agregação de peso da carteira, usamos o valor investido como proxy se market_value for nulo
        val_for_agg = market_value if market_value is not None else invested_value
        total_market_value += val_for_agg
        
        asset_class = asset.asset_class or "Outros"
        if asset_class not in class_aggregation:
            class_aggregation[asset_class] = 0.0
        class_aggregation[asset_class] += val_for_agg
        
        by_asset.append({
            "name": asset.ticker or "Desconhecido",
            "asset_class": asset_class,
            "quantity": qty,
            "avg_price": avg_p,
            "invested_value": invested_value,
            "market_value": market_value,
            "market_price": market_price,
            "market_data_provider": market_data_provider,
            "price_date": price_date,
            "fetched_at": fetched_at,
            "fx_source_ticker": fx_source_ticker,
            "position_date": pos.reference_date,
            "has_market_value": has_market_value
        })

    # 2nd pass: calculate weights and format
    formatted_by_asset = []
    for item in by_asset:
        val_for_weight = item["market_value"] if item["market_value"] is not None else item["invested_value"]
        allocation_pct = (val_for_weight / total_market_value * 100) if total_market_value > 0 else 0.0
        
        profit = None
        if item["market_value"] is not None:
            profit = item["market_value"] - item["invested_value"]
            
        formatted_by_asset.append({
            "name": item["name"],
            "asset_class": item["asset_class"],
            "quantity": item["quantity"],
            "avg_price": item["avg_price"],
            "invested_value": item["invested_value"],
            "market_value": item["market_value"],
            "profit": profit,
            "allocation_percent": allocation_pct,
            "market_price": item["market_price"],
            "market_data_provider": item["market_data_provider"],
            "price_date": item["price_date"],
            "fetched_at": item["fetched_at"],
            "fx_source_ticker": item["fx_source_ticker"],
            "position_date": item["position_date"],
            "has_market_value": item["has_market_value"]
        })
        
    formatted_by_class = []
    for k, v in class_aggregation.items():
        formatted_by_class.append({
            "name": k,
            "market_value": v
        })
        
    return {
        "by_class": formatted_by_class,
        "by_asset": formatted_by_asset
    }

from backend.infrastructure.persistence.models.wealth.income_event import IncomeEventModel

@router.get("/dividends/history", response_model=List[Dict[str, Any]])
async def get_dividends_history(
    account_id: str = Query(None),
    current_user: UserResponseDTO = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session)
):
    """
    Retorna todo o histórico de eventos de proventos do usuário.
    O frontend fará o agrupamento mensal e filtragem YTD de acordo com sua necessidade.
    """
    stmt = (
        select(IncomeEventModel, AssetModel.ticker)
        .outerjoin(AssetModel, IncomeEventModel.asset_id == AssetModel.id)
    )
    if account_id:
        stmt = stmt.where(IncomeEventModel.account_id == account_id)

    stmt = stmt.order_by(IncomeEventModel.payment_date.asc())

    result = await session.execute(stmt)
    rows = result.all()

    events = []
    for result_row in rows:
        # SQLAlchemy returns a pair for this SELECT. Accepting a model instance
        # preserves compatibility with existing lightweight scalar test doubles.
        if isinstance(result_row, IncomeEventModel):
            row, ticker = result_row, None
        else:
            row, ticker = result_row
        events.append({
            "data_pagamento": row.payment_date.isoformat() if row.payment_date else None,
            "valor": float(row.gross_amount or 0),
            "tipo_evento": row.event_type if row.event_type else None,
            "ticker": ticker or "Outros",
            "cotas": float(row.quantity or 0),
            "valor_por_cota": float(row.value_per_unit or 0),
            "yoc": float(row.yoc) if row.yoc is not None else None,
            "dy": float(row.dy) if row.dy is not None else None,
        })

    return events

@router.get("/dividends/breakdown", response_model=List[Dict[str, Any]])
async def get_dividends_breakdown(
    account_id: str = Query(None),
    current_user: UserResponseDTO = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session)
):
    """
    Retorna o total recebido agrupado por ativo.
    """
    stmt = select(
        AssetModel.ticker,
        func.sum(IncomeEventModel.gross_amount).label("total_received")
    ).join(
        AssetModel, IncomeEventModel.asset_id == AssetModel.id
    )
    
    if account_id:
        stmt = stmt.where(IncomeEventModel.account_id == account_id)
        
    stmt = stmt.group_by(AssetModel.ticker).order_by(func.sum(IncomeEventModel.gross_amount).desc())
    
    result = await session.execute(stmt)
    rows = result.all()
    
    breakdown = []
    for ticker, total in rows:
        breakdown.append({
            "ticker": ticker or "Desconhecido",
            "total_received": float(total or 0)
        })
        
    return breakdown

@router.get("/asset/{ticker}", response_model=Dict[str, Any])
async def get_asset_detail(
    ticker: str,
    account_id: str = Query(None),
    current_user: UserResponseDTO = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
    include_market: bool = True,
):
    """
    Retorna os detalhes de um ativo específico, combinando dados governados (posição, custo, proventos)
    com enriquecimento de mercado (MarketDataService) para cotação e histórico, sem persistir mercado.
    """
    # 1. Encontrar o Asset pelo Ticker
    stmt_asset = select(AssetModel).where(AssetModel.ticker == ticker)
    result_asset = await session.execute(stmt_asset.limit(1))
    asset = result_asset.scalar_one_or_none()
    
    if not asset:
        raise HTTPException(status_code=404, detail="Ativo não encontrado")
        
    # 2. Obter a posição mais recente vinculada a uma conta do usuário
    stmt_pos = select(PositionSnapshotModel).where(
        PositionSnapshotModel.asset_id == asset.id
    ).order_by(PositionSnapshotModel.reference_date.desc()).limit(1)
    
    if account_id:
        stmt_pos = stmt_pos.where(PositionSnapshotModel.account_id == account_id)
        
    result_pos = await session.execute(stmt_pos)
    pos = result_pos.scalar_one_or_none()
    
    if not pos:
        raise HTTPException(status_code=404, detail="Ativo não encontrado na carteira do usuário")
    
    qty = float(pos.quantity or 0) if pos else 0.0
    avg_price = float(pos.avg_price or 0) if pos else 0.0
    invested_value = qty * avg_price
    
    # 3. Market Data (Valuation)
    current_value_governed = float(pos.current_value) if (pos and pos.current_value is not None) else None
    market = await market_data_service.get_asset_market(
        asset.ticker, asset.asset_class,
        needs_quote=current_value_governed is None,
        needs_indicators=asset.asset_class != "CRYPTO",
    ) if include_market and settings.YFINANCE_ENABLED and asset.asset_class in MARKET_PRICE_CLASSES else {}
    quote = market.get("quote")
    
    market_price = None
    market_value = None
    gain = None
    
    if current_value_governed is not None:
        market_value = current_value_governed
        if qty > 0:
            market_price = market_value / qty
        gain = market_value - invested_value
    elif quote:
        market_price = float(quote.price)
        market_value = market_price * qty
        gain = market_value - invested_value

    # 4. Peso no portfólio (Aproximação: buscar patrimônio do último snapshot)
    stmt_port = select(PortfolioSnapshotModel.patrimonio).order_by(
        PortfolioSnapshotModel.reference_month.desc()
    ).limit(1)
    
    if account_id:
        stmt_port = stmt_port.where(PortfolioSnapshotModel.account_id == account_id)
        
    result_port = await session.execute(stmt_port)
    total_wealth = float(result_port.scalar_one_or_none() or 0)
    
    peso = 0.0
    if total_wealth > 0 and market_value is not None:
        peso = (market_value / total_wealth) * 100
    elif total_wealth > 0:
        peso = (invested_value / total_wealth) * 100

    # 5. Proventos (Income Events)
    stmt_income = select(IncomeEventModel).where(IncomeEventModel.asset_id == asset.id)
    result_income = await session.execute(stmt_income)
    income_rows = result_income.scalars().all()
    
    total_dividends = 0.0
    last_12m_dividends = 0.0
    one_year_ago = datetime.utcnow() - timedelta(days=365)
    
    dividend_items = []
    observed_income_12m = []
    missing_income_12m = False
    for inc in income_rows:
        val = float(inc.gross_amount or 0)
        total_dividends += val
        
        # Considerar a conversão segura para data
        inc_date = None
        if isinstance(inc.payment_date, datetime):
            inc_date = inc.payment_date
        elif inc.payment_date:
            from datetime import date
            if isinstance(inc.payment_date, date):
                inc_date = datetime.combine(inc.payment_date, datetime.min.time())
                
        if inc_date and inc_date >= one_year_ago:
            last_12m_dividends += val
        if inc.account_id == pos.account_id:
            if inc_date is None or (inc_date >= one_year_ago and inc.gross_amount is None):
                missing_income_12m = True
            elif inc_date >= one_year_ago:
                observed_income_12m.append(inc.gross_amount)
            
        dividend_items.append({
            "data": inc_date.strftime("%Y-%m-%d") if inc_date else None,
            "valor": val,
            "tipo": inc.event_type
        })
        
    yoc = None
    if not missing_income_12m and observed_income_12m and pos.quantity and pos.avg_price:
        cost = Decimal(str(pos.quantity)) * Decimal(str(pos.avg_price))
        if cost > 0:
            yoc = float(sum(observed_income_12m, Decimal(0)) / cost * 100)
    
    # Ordenar dividendos decrescente por data para o frontend
    dividend_items.sort(key=lambda x: x["data"] or "", reverse=True)

    # 6. Histórico de Mercado (Read Model apenas)
    history_data = market.get("history", [])
        
    market_data_available = len(history_data) > 0

    # 7. Indicadores Fundamentalistas
    indicators_data = market.get("indicators", {})
        
    indicators_available = len(indicators_data) > 0

    # 8. Marcos Históricos (Timeline)
    timeline = []
    
    # 8.1 Primeiro Aporte
    stmt_first_pos = select(PositionSnapshotModel).where(
        PositionSnapshotModel.asset_id == asset.id,
        PositionSnapshotModel.quantity > 0
    ).order_by(PositionSnapshotModel.reference_date.asc()).limit(1)
    if account_id:
        stmt_first_pos = stmt_first_pos.where(PositionSnapshotModel.account_id == account_id)
        
    result_first_pos = await session.execute(stmt_first_pos)
    first_pos = result_first_pos.scalar_one_or_none()
    
    if first_pos:
        timeline.append({
            "date": first_pos.reference_date,
            "title": "Primeiro Aporte",
            "description": f"Início da posição em {asset.ticker}",
            "type": "compra"
        })
        
    # 8.2 Primeiro e Maior Provento
    from datetime import date
    def format_date(d):
        if isinstance(d, datetime): return d.strftime("%Y-%m-%d")
        if isinstance(d, date): return d.strftime("%Y-%m-%d")
        return str(d)

    valid_incomes = [inc for inc in income_rows if inc.payment_date]
    if valid_incomes:
        # Sort by date asc
        sorted_incomes = sorted(valid_incomes, key=lambda x: x.payment_date if isinstance(x.payment_date, datetime) else datetime.combine(x.payment_date, datetime.min.time()))
        first_inc = sorted_incomes[0]
        
        timeline.append({
            "date": format_date(first_inc.payment_date),
            "title": "Primeiro Provento",
            "description": f"Recebeu {first_inc.event_type} de R$ {float(first_inc.gross_amount or 0):.2f}",
            "type": "provento"
        })
        
        # Maior provento
        max_inc = max(valid_incomes, key=lambda x: float(x.gross_amount or 0))
        if max_inc != first_inc and float(max_inc.gross_amount or 0) > float(first_inc.gross_amount or 0):
            timeline.append({
                "date": format_date(max_inc.payment_date),
                "title": "Recorde de Provento",
                "description": f"Maior pagamento de {max_inc.event_type} (R$ {float(max_inc.gross_amount or 0):.2f})",
                "type": "provento_recorde"
            })
            
    # 8.3 Marcos de Valorização (se houver lucro)
    valuation_date = pos.reference_date if current_value_governed is not None else quote.price_date if quote else None
    if valuation_date and invested_value > 0 and gain is not None and gain > 0:
        gain_pct = (gain / invested_value) * 100
        if gain_pct >= 50:
            timeline.append({
                "date": format_date(valuation_date),
                "title": "Super Valorização",
                "description": f"Ativo atingiu mais de 50% de ganho de capital",
                "type": "gain_50"
            })
        elif gain_pct >= 20:
            timeline.append({
                "date": format_date(valuation_date),
                "title": "Ótima Valorização",
                "description": f"Ativo atingiu mais de 20% de ganho de capital",
                "type": "gain_20"
            })
        elif gain_pct >= 10:
            timeline.append({
                "date": format_date(valuation_date),
                "title": "Boa Valorização",
                "description": f"Ativo rompeu a marca de 10% de ganho",
                "type": "gain_10"
            })

    # Sort timeline by date descending
    timeline.sort(key=lambda x: x["date"], reverse=True)

    return {
        "position": {
            "ticker": asset.ticker,
            "quantidade": qty,
            "preco_medio": avg_price,
            "valor_investido": invested_value,
            "preco_atual": market_price,
            "valor_atual": market_value,
            "ganho": gain,
            "position_date": pos.reference_date,
            "valuation_source": "GOVERNANCE" if current_value_governed is not None else quote.provider if quote else None,
            "price_date": quote.price_date.isoformat() if quote and quote.price_date else None,
            "fetched_at": quote.timestamp.isoformat() if quote else None,
            "fx_source_ticker": quote.fx_source_ticker if quote else None,
            "asset_class": asset.asset_class or "Desconhecido",
            "asset_subclass": "N/A",
            "peso": peso
        },
        "market_data": {
            "available": market_data_available,
            "provider": "YFINANCE" if market_data_available else None,
            "currency": "BRL" if market_data_available else None,
            "history": history_data
        },
        "indicators": {
            "available": indicators_available,
            "indicators": indicators_data
        },
        "dividends": {
            "items": dividend_items,
            "kpis": {
                "total": total_dividends,
                "last_12m": last_12m_dividends,
                "yield_on_cost_12m_pct": yoc,
            }
        },
        "timeline": timeline
    }

from typing import Dict, Any, List
from fastapi import APIRouter, Depends, Query, HTTPException, Response
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from sqlalchemy import func
from datetime import date, datetime
import json
from datetime import timezone
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from backend.application.services.local_ledger_scope import CertifiedLedgerScope, LedgerScopeDenied
from backend.api.dependencies.wealth import require_wealth_scope, require_wealth_when_enabled
from backend.application.services.wealth_scope import CertifiedWealthScope, WealthScopeDenied
from backend.core.config import settings
from backend.domains.wealth.desired_allocation import ASSET_CLASSES, validate_desired_allocation
from backend.domains.wealth.manual_allocation_simulation import simulate_declared_allocation
from backend.application.services.portfolio_readiness import read_portfolio_readiness
from backend.application.services.observed_composition_read import read_observed_composition
from backend.application.services.owned_asset_detail import (
    OwnedAssetScopeUnavailable, list_owned_asset_details,
)
from backend.application.services.myprofit_owner_scope import owned_myprofit_scope, MyProfitOwnerScopeDenied
from backend.domain.enums.provider_type import ProviderType
from backend.application.exceptions.planning_portfolio_source_error import (
    PlanningPortfolioSourceError, PortfolioSourceFailure,
)

from backend.api.dependencies.auth import get_current_user
from backend.api.dependencies.database import get_db_session
from backend.application.dtos.user_response_dto import UserResponseDTO
from backend.infrastructure.persistence.models.wealth.portfolio_snapshot import PortfolioSnapshotModel

router = APIRouter(prefix="/investments", tags=["Investments"])


@router.get("/observed-composition")
def observed_composition(response: Response, as_of: date | None = None,
                         top_n: int = Query(5, ge=1, le=20),
                         current_user: UserResponseDTO = Depends(get_current_user),
                         scope: CertifiedLedgerScope | CertifiedWealthScope = Depends(require_wealth_scope)):
    """MyProfit source values only; no 10.5-B certification or real rebalancing."""
    response.headers["Cache-Control"] = "no-store"
    if as_of is not None and as_of > date.today():
        raise HTTPException(422, detail={"code": "FUTURE_REFERENCE_DATE"})
    try:
        return read_observed_composition(scope.db, current_user.id, as_of or date.today(), top_n)
    except Exception as error:
        from backend.application.exceptions.smart_context_ownership_error import (
            SmartContextOwnershipInconsistentError, SmartContextOwnershipUnavailableError,
        )
        if isinstance(error, (SmartContextOwnershipInconsistentError, SmartContextOwnershipUnavailableError)):
            raise HTTPException(403, detail={"code": "PORTFOLIO_SCOPE_UNAUTHORIZED"}) from None
        raise


@router.get("/owned-assets")
def owned_asset_identities(response: Response,
                           as_of: date | None = None,
                           current_user: UserResponseDTO = Depends(get_current_user),
                           scope: CertifiedLedgerScope | CertifiedWealthScope = Depends(require_wealth_scope)):
    """Stable catalog IDs for owned, recorded positions; not certified values."""
    response.headers["Cache-Control"] = "no-store"
    if as_of is not None and as_of > date.today():
        raise HTTPException(422, detail={"code": "FUTURE_REFERENCE_DATE"})
    try:
        return list_owned_asset_details(scope.db, current_user.id, as_of or date.today())
    except OwnedAssetScopeUnavailable:
        raise HTTPException(403, detail={"code": "PORTFOLIO_SCOPE_UNAUTHORIZED_OR_UNAVAILABLE"}) from None


@router.get("/owned-assets/{asset_id}")
def owned_asset_detail(asset_id: str, response: Response,
                       as_of: date | None = None,
                       current_user: UserResponseDTO = Depends(get_current_user),
                       scope: CertifiedLedgerScope | CertifiedWealthScope = Depends(require_wealth_scope)):
    """Read one owned position by immutable catalog ID, never by its label."""
    response.headers["Cache-Control"] = "no-store"
    try:
        from uuid import UUID
        UUID(asset_id)
    except ValueError:
        raise HTTPException(422, detail={"code": "ASSET_ID_INVALID"}) from None
    if as_of is not None and as_of > date.today():
        raise HTTPException(422, detail={"code": "FUTURE_REFERENCE_DATE"})
    try:
        listing = list_owned_asset_details(scope.db, current_user.id, as_of or date.today(), asset_id)
    except OwnedAssetScopeUnavailable:
        raise HTTPException(403, detail={"code": "PORTFOLIO_SCOPE_UNAUTHORIZED_OR_UNAVAILABLE"}) from None
    for item in listing["items"]:
        if item["identity"]["asset_id"] == asset_id:
            return {"state": listing["state"], "coverage": listing["coverage"],
                    "portfolio_readiness": listing["portfolio_readiness"], **item}
    raise HTTPException(404, detail={"code": "OWNED_ASSET_NOT_FOUND"})


@router.get("/portfolio-readiness")
def portfolio_readiness(response: Response,
                        as_of: date | None = None,
                        current_user: UserResponseDTO = Depends(get_current_user),
                        scope: CertifiedLedgerScope | CertifiedWealthScope = Depends(require_wealth_scope)):
    """Evidence inventory, never certified 10.5-B valuation or composition."""
    response.headers["Cache-Control"] = "no-store"
    if as_of is not None and as_of > date.today():
        raise HTTPException(422, detail={"code": "FUTURE_REFERENCE_DATE"})
    try:
        return read_portfolio_readiness(scope.db, current_user.id, as_of or date.today())
    except PlanningPortfolioSourceError as error:
        if error.reason == PortfolioSourceFailure.FORBIDDEN:
            raise HTTPException(403, detail={"code": "PORTFOLIO_SCOPE_UNAUTHORIZED"}) from None
        raise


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


def _desired_ready(scope: CertifiedLedgerScope | CertifiedWealthScope) -> bool:
    return scope.db.execute(text("SELECT 1 FROM sqlite_master WHERE type='table' AND name='desired_allocations'")).scalar_one_or_none() is not None


@router.get("/desired-allocation", name="get_desired_allocation")
def get_desired_allocation(current_user: UserResponseDTO = Depends(get_current_user),
                           scope: CertifiedLedgerScope | CertifiedWealthScope = Depends(require_wealth_scope)):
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
                                     scope: CertifiedLedgerScope | CertifiedWealthScope = Depends(require_wealth_scope)):
    if not _desired_ready(scope):
        return {"state": "PENDING_MIGRATION", "revisions": []}
    rows = scope.db.execute(text("SELECT revision, classes_json, changed_at FROM desired_allocation_revisions "
                                 "WHERE user_id=:owner ORDER BY revision DESC"), {"owner": current_user.id.hex}).mappings().all()
    return {"state": "AVAILABLE", "revisions": [{"revision": row["revision"],
            "classes": json.loads(row["classes_json"]), "changed_at": row["changed_at"]} for row in rows]}


@router.put("/desired-allocation", name="set_desired_allocation")
def set_desired_allocation(body: DesiredAllocationInput,
                           current_user: UserResponseDTO = Depends(get_current_user),
                           scope: CertifiedLedgerScope | CertifiedWealthScope = Depends(require_wealth_scope)):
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
        scope.begin_write("wealth.write" if settings.WEALTH_SCOPE_ENABLED else "governance.write")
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
    except (WealthScopeDenied, LedgerScopeDenied):
        scope.db.rollback()
        raise HTTPException(403, detail={"code": "ALLOCATION_SCOPE_UNAVAILABLE"}) from None
    except IntegrityError:
        scope.db.rollback()
        raise HTTPException(409, detail={"code": "DESIRED_ALLOCATION_REVISION_CONFLICT"}) from None
    except SQLAlchemyError:
        scope.db.rollback()
        raise HTTPException(503, detail={"code": "DESIRED_ALLOCATION_WRITE_UNAVAILABLE"}) from None
    return {"state": "ACTIVE", "revision": revision, "classes": classes, "updated_at": changed}


async def _legacy_owned_scope(session: AsyncSession, user_id, account_id: str | None,
                              provider: ProviderType) -> tuple[str, tuple[str, ...]]:
    try:
        return await owned_myprofit_scope(session, user_id, account_id, provider)
    except MyProfitOwnerScopeDenied:
        raise HTTPException(403, detail={"code": "PORTFOLIO_SCOPE_UNAUTHORIZED_OR_UNAVAILABLE"}) from None


@router.get("/evolution/summary", response_model=Dict[str, Any], dependencies=[Depends(require_wealth_when_enabled)])
async def get_evolution_summary(
    account_id: str = Query(None),
    current_user: UserResponseDTO = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session)
):
    """
    Retorna o resumo da evolução patrimonial para o Dashboard.
    """
    account_id, run_ids = await _legacy_owned_scope(session, current_user.id, account_id,
                                                    ProviderType.MYPROFIT_EVOLUCAO)
    # The latest observed month belongs to one portfolio scope.
    stmt_latest = select(PortfolioSnapshotModel).where(
        PortfolioSnapshotModel.account_id == account_id, PortfolioSnapshotModel.run_id.in_(run_ids))
    stmt_latest = stmt_latest.order_by(PortfolioSnapshotModel.reference_month.desc()).limit(1)
    
    result_latest = await session.execute(stmt_latest)
    latest_snapshot = result_latest.scalar_one_or_none()

    if not latest_snapshot:
        return {
            "current_wealth": None,
            "current_wealth_decimal": None,
            "reference_month": None,
            "accumulated_return_pct": None,
            "total_dividends": None,
            "total_invested": None,
            "yield_on_cost_pct": None,
            "ibov_acumulado": None,
            "cdi_acumulado": None,
            "alpha_vs_ibov": None,
            "alpha_vs_cdi": None,
            "observation_basis": None,
        }

    # Keep source-reported measures; capital flows are not cost basis and
    # benchmark columns alone do not certify comparable alpha.
    def to_pct(val):
        return float(val * 100) if val is not None else None

    accumulated_return_pct = to_pct(latest_snapshot.pct_acumulada)
    ibov_acumulado = to_pct(latest_snapshot.ibov_acumulado)
    cdi_acumulado = to_pct(latest_snapshot.cdi_acumulado)

    return {
        "current_wealth": float(latest_snapshot.patrimonio),
        "current_wealth_decimal": str(latest_snapshot.patrimonio),
        "reference_month": latest_snapshot.reference_month,
        "accumulated_return_pct": accumulated_return_pct if latest_snapshot.pct_acumulada is not None else None,
        "total_dividends": None,
        "total_invested": None,
        "yield_on_cost_pct": None,
        "ibov_acumulado": ibov_acumulado,
        "cdi_acumulado": cdi_acumulado,
        "alpha_vs_ibov": None,
        "alpha_vs_cdi": None,
        "observation_basis": "MYPROFIT_EVOLUTION_SOURCE_REPORTED",
    }

@router.get("/evolution/history", response_model=List[Dict[str, Any]], dependencies=[Depends(require_wealth_when_enabled)])
async def get_evolution_history(
    account_id: str = Query(None),
    current_user: UserResponseDTO = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session)
):
    """
    Retorna a série histórica da evolução patrimonial e benchmarks.
    O frontend espera um array de pontos mensais ordenados cronologicamente (crescente).
    """
    account_id, run_ids = await _legacy_owned_scope(session, current_user.id, account_id,
                                                    ProviderType.MYPROFIT_EVOLUCAO)
    stmt = select(PortfolioSnapshotModel).where(
        PortfolioSnapshotModel.account_id == account_id, PortfolioSnapshotModel.run_id.in_(run_ids))
        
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


@router.get("/dashboard/allocation", response_model=Dict[str, Any], dependencies=[Depends(require_wealth_when_enabled)])
async def get_dashboard_allocation(
    account_id: str = Query(None),
    current_user: UserResponseDTO = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
    include_market: bool = True,
):
    """Retained legacy path; uncertified mixed-basis weights are unavailable."""
    await _legacy_owned_scope(session, current_user.id, account_id, ProviderType.MYPROFIT_ATIVOS)
    raise HTTPException(409, detail={"code": "LEGACY_ALLOCATION_UNCERTIFIED",
                                     "readiness": "/api/v1/investments/portfolio-readiness"})


from backend.infrastructure.persistence.models.wealth.income_event import IncomeEventModel

@router.get("/dividends/history", response_model=List[Dict[str, Any]], dependencies=[Depends(require_wealth_when_enabled)])
async def get_dividends_history(
    account_id: str = Query(None),
    current_user: UserResponseDTO = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session)
):
    """
    Retorna todo o histórico de eventos de proventos do usuário.
    O frontend fará o agrupamento mensal e filtragem YTD de acordo com sua necessidade.
    """
    account_id, run_ids = await _legacy_owned_scope(session, current_user.id, account_id,
                                                    ProviderType.MYPROFIT_PROVENTOS)
    stmt = (
        select(IncomeEventModel, AssetModel.ticker)
        .outerjoin(AssetModel, IncomeEventModel.asset_id == AssetModel.id)
        .where(IncomeEventModel.account_id == account_id,
               IncomeEventModel.run_id.in_(run_ids),
               IncomeEventModel.payment_date <= date.today())
    )
    stmt = stmt.order_by(IncomeEventModel.payment_date.asc())

    result = await session.execute(stmt)
    rows = result.all()

    events = []
    for row, ticker in rows:
        events.append({
            "data_pagamento": row.payment_date.isoformat() if row.payment_date else None,
            "valor": None,
            "recorded_amount": str(row.gross_amount) if row.gross_amount is not None else None,
            "currency": None,
            "tipo_evento": row.event_type if row.event_type else None,
            "ticker": ticker or "Outros",
            "cotas": float(row.quantity) if row.quantity is not None else None,
            "valor_por_cota": float(row.value_per_unit) if row.value_per_unit is not None else None,
            "yoc": float(row.yoc) if row.yoc is not None else None,
            "dy": float(row.dy) if row.dy is not None else None,
        })

    return events

@router.get("/dividends/breakdown", response_model=List[Dict[str, Any]], dependencies=[Depends(require_wealth_when_enabled)])
async def get_dividends_breakdown(
    account_id: str = Query(None),
    current_user: UserResponseDTO = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session)
):
    """
    Retorna o total recebido agrupado por ativo.
    """
    account_id, run_ids = await _legacy_owned_scope(session, current_user.id, account_id,
                                                    ProviderType.MYPROFIT_PROVENTOS)
    stmt = select(
        AssetModel.ticker,
        func.count(IncomeEventModel.id).label("event_count")
    ).join(
        AssetModel, IncomeEventModel.asset_id == AssetModel.id
    ).where(IncomeEventModel.account_id == account_id,
            IncomeEventModel.run_id.in_(run_ids),
            IncomeEventModel.payment_date <= date.today())
    
    stmt = stmt.group_by(AssetModel.ticker).order_by(func.count(IncomeEventModel.id).desc())
    
    result = await session.execute(stmt)
    rows = result.all()
    
    breakdown = []
    for ticker, event_count in rows:
        breakdown.append({
            "ticker": ticker or "Desconhecido",
            "total_received": None,
            "event_count": event_count,
            "currency": None,
            "reason": "PRESENTATION_CURRENCY_NOT_PROVEN_FOR_LEGACY_AGGREGATE",
        })
        
    return breakdown

@router.get("/asset/{ticker}", response_model=Dict[str, Any], dependencies=[Depends(require_wealth_when_enabled)])
async def get_asset_detail(
    ticker: str,
    account_id: str = Query(None),
    current_user: UserResponseDTO = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
    include_market: bool = True,
):
    """Legacy ticker link with owned position facts and separate public context.

    Currency, valuation, return and portfolio weight remain unavailable until
    their own evidence contracts are satisfied. The stable route is owned-assets.
    """
    account_id, position_runs = await _legacy_owned_scope(
        session, current_user.id, account_id, ProviderType.MYPROFIT_ATIVOS)
    _, income_runs = await _legacy_owned_scope(
        session, current_user.id, account_id, ProviderType.MYPROFIT_PROVENTOS)
    asset = (await session.execute(select(AssetModel).where(AssetModel.ticker == ticker))).scalar_one_or_none()
    if asset is None:
        raise HTTPException(404, detail={"code": "OWNED_ASSET_NOT_FOUND"})
    positions = (await session.execute(select(PositionSnapshotModel).where(
        PositionSnapshotModel.asset_id == asset.id,
        PositionSnapshotModel.account_id == account_id,
        PositionSnapshotModel.run_id.in_(position_runs),
    ).order_by(PositionSnapshotModel.reference_date.desc(), PositionSnapshotModel.id.desc())
        .limit(1))).scalars().all()
    if not positions:
        raise HTTPException(404, detail={"code": "OWNED_ASSET_NOT_FOUND"})
    position = positions[0]
    realized = (await session.execute(select(IncomeEventModel).where(
        IncomeEventModel.asset_id == asset.id,
        IncomeEventModel.account_id == account_id,
        IncomeEventModel.run_id.in_(income_runs),
        IncomeEventModel.payment_date <= date.today(),
    ).order_by(IncomeEventModel.payment_date.desc(), IncomeEventModel.id.desc()))).scalars().all()
    market = await market_data_service.get_asset_market(
        asset.ticker, asset.asset_class, needs_quote=False,
        needs_indicators=asset.asset_class != "CRYPTO",
    ) if include_market and settings.YFINANCE_ENABLED and asset.asset_class in MARKET_PRICE_CLASSES else {}
    history = market.get("history", [])
    indicators = market.get("indicators", {})
    first_position = (await session.execute(select(PositionSnapshotModel.reference_date).where(
        PositionSnapshotModel.asset_id == asset.id,
        PositionSnapshotModel.account_id == account_id,
        PositionSnapshotModel.run_id.in_(position_runs),
        PositionSnapshotModel.quantity > 0,
    ).order_by(PositionSnapshotModel.reference_date.asc()).limit(1))).scalar_one_or_none()
    return {
        "position": {
            "ticker": asset.ticker, "asset_id": asset.id,
            "quantidade": float(position.quantity) if position.quantity is not None else None,
            "quantity_decimal": str(position.quantity) if position.quantity is not None else None,
            "preco_medio": float(position.avg_price) if position.avg_price is not None else None,
            "average_price_decimal": str(position.avg_price) if position.avg_price is not None else None,
            "valor_investido": None, "preco_atual": None, "valor_atual": None,
            "reported_current_value": str(position.current_value) if position.current_value is not None else None,
            "ganho": None, "peso": None, "position_date": position.reference_date,
            "valuation_source": None, "price_date": None, "fetched_at": None,
            "fx_source_ticker": None, "asset_class": asset.asset_class,
            "asset_subclass": None, "value_status": "OBSERVED_NOT_CERTIFIED",
            "native_currency": None, "presentation_currency": None,
        },
        "market_data": {"available": bool(history), "provider": "YFINANCE" if history else None,
                        "currency": None, "history": history},
        "indicators": {"available": bool(indicators), "indicators": indicators},
        "dividends": {"items": [
            {"data": event.payment_date.isoformat(), "valor": None,
             "recorded_amount": str(event.gross_amount) if event.gross_amount is not None else None,
             "currency": None, "tipo": event.event_type}
            for event in realized],
            "kpis": {"total": None, "last_12m": None, "yield_on_cost_12m_pct": None},
            "coverage": "PRESENTATION_CURRENCY_AND_AMOUNT_BASIS_UNVERIFIED"},
        "timeline": [{"date": first_position, "title": "Primeira posição observada",
                      "description": "Data de posição registrada na fonte", "type": "observation"}]
            if first_position else [],
    }

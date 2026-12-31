"""Authenticated Market V1 surface over the five admitted R3 BCB/SGS series."""
from datetime import datetime, timezone
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Path, Query, Request
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.api.dependencies.auth import get_current_user
from backend.application.dtos.user_response_dto import UserResponseDTO
from backend.application.exceptions.smart_context_ownership_error import (
    SmartContextOwnershipInconsistentError, SmartContextOwnershipUnavailableError,
)
from backend.application.services.external_observation_store import ExternalObservationStoreService
from backend.application.services.governed_external_ingestion import (
    AcquisitionIntent, GovernedExternalIngestionService, GovernedIngestionError,
)
from backend.application.services.manual_external_refresh import ManualExternalRefreshService, ManualRefreshRequest
from backend.application.services.market_read import market_registry, read_market_series
from backend.application.services.market_radar_read import read_market_radar
from backend.application.services.public_asset_read import read_public_asset
from backend.application.services.market_explore_read import compare_assets
from backend.application.services.market_data_service import market_data_service
from backend.application.services.announced_income_agenda import read_announced_income_agenda
from backend.application.services.single_tenant_user_scope import SingleTenantUserScopeGuard
from backend.database.session import SessionLocal, get_db
from backend.domains.external_context import RegistryKey, all_series, resolve_series_by_key
from backend.infrastructure.external.bcb_sgs_adapter import BCBSGSAdapter
from backend.infrastructure.external.bcb_sgs_client import BCBSGSClient
from backend.infrastructure.persistence.watchlist_tables import watchlist_entries
from backend.integrations.brapi.provider import ADMITTED_SYMBOLS, DEMO_SYMBOLS
from backend.infrastructure.external.cvm_public_adapter import SOURCES


router = APIRouter(prefix="/market", tags=["Market V1"])


@router.get("/integrations/health")
def market_integrations_health(
    current_user: UserResponseDTO = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Read-only diagnostic health of public market integrations (zero external network I/O)."""
    _owner(db, current_user)
    bcb_snapshots = []
    for item in all_series():
        try:
            bcb_snapshots.append(read_market_series(db, item.registry_key, days=30))
        except Exception:
            bcb_snapshots.append({
                "key": item.registry_key.value,
                "value_status": "UNAVAILABLE",
                "freshness": "UNAVAILABLE",
                "last_success_at": None,
            })
    return market_data_service.get_integration_health(bcb_series=bcb_snapshots)


@router.get("/brapi/credential")
def brapi_credential(current_user: UserResponseDTO = Depends(get_current_user),
                     db: Session = Depends(get_db)):
    _owner(db, current_user)
    return {"state": market_data_service.brapi_provider.credential_state,
            "plan": "FREE_ONLY", "quota": "NOT_VERIFIED_BY_LOCAL_COUNTER"}


@router.post("/brapi/credential/probe")
def probe_brapi_credential(current_user: UserResponseDTO = Depends(get_current_user),
                           db: Session = Depends(get_db)):
    _owner(db, current_user)
    db.rollback()
    return {"state": market_data_service.probe_brapi_credential(),
            "plan": "FREE_ONLY", "quota": "PROVIDER_HEADERS_REQUIRED_FOR_BALANCE"}


@router.get("/fundamentals/cvm/{dataset}")
def cvm_fundamentals(dataset: str, current_user: UserResponseDTO = Depends(get_current_user),
                     db: Session = Depends(get_db)):
    _owner(db, current_user)
    if dataset not in SOURCES:
        raise HTTPException(404, detail={"code": "CVM_DATASET_NOT_ADMITTED"})
    db.rollback()
    return market_data_service.get_cvm_public_facts(dataset)


@router.get("/news/cvm")
def cvm_official_news(current_user: UserResponseDTO = Depends(get_current_user),
                      db: Session = Depends(get_db)):
    _owner(db, current_user)
    db.rollback()
    return market_data_service.get_cvm_official_events()


@router.get("/announced-distributions/cvm")
def cvm_announced_distributions(current_user: UserResponseDTO = Depends(get_current_user),
                                db: Session = Depends(get_db)):
    _owner(db, current_user)
    db.rollback()
    return read_announced_income_agenda(market_data_service.get_cvm_official_events())


@router.get("/instruments/cvm-fca")
def cvm_fca_instruments(current_user: UserResponseDTO = Depends(get_current_user),
                        db: Session = Depends(get_db), year: int = Query(2026, ge=2024, le=2026)):
    _owner(db, current_user)
    db.rollback()
    return market_data_service.get_cvm_fca_instrument_evidence(year)


@router.get("/fundamentals/cvm-annual-comparison")
def cvm_annual_comparison(current_user: UserResponseDTO = Depends(get_current_user),
                          db: Session = Depends(get_db)):
    _owner(db, current_user)
    db.rollback()
    return market_data_service.get_cvm_annual_comparison()


class ExploreAsset(BaseModel):
    model_config = ConfigDict(extra="forbid")
    market: str = Field(pattern=r"^B3$")
    symbol: str = Field(pattern=r"^[A-Z0-9]{4,8}$")


class ExploreRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    assets: list[ExploreAsset] = Field(min_length=2, max_length=5)
    period: str = Field(pattern=r"^(1mo|3mo)$")


@router.get("/catalog")
def asset_catalog(current_user: UserResponseDTO = Depends(get_current_user), db: Session = Depends(get_db)):
    _owner(db, current_user)
    owned = db.execute(select(watchlist_entries.c.market, watchlist_entries.c.symbol).where(
        watchlist_entries.c.user_id == current_user.id)).all()
    by_identity = {("B3", symbol): {"market": "B3", "symbol": symbol,
                   "source": "BRAPI_DEMO" if symbol in DEMO_SYMBOLS else "BRAPI_AUTHENTICATED"}
                   for symbol in sorted(ADMITTED_SYMBOLS)}
    for market, symbol in owned:
        by_identity.setdefault((market, symbol), {"market": market, "symbol": symbol, "source": "WATCHLIST"})
    return list(by_identity.values())


@router.post("/explore/compare")
def explore_compare(body: ExploreRequest, current_user: UserResponseDTO = Depends(get_current_user),
                    db: Session = Depends(get_db)):
    _owner(db, current_user)
    identities = [(item.market, item.symbol) for item in body.assets]
    if len(set(identities)) != len(identities):
        raise HTTPException(422, detail={"code": "EXPLORE_DUPLICATE_ASSET"})
    if any(symbol not in ADMITTED_SYMBOLS for _, symbol in identities):
        raise HTTPException(422, detail={"code": "EXPLORE_SOURCE_NOT_ADMITTED"})
    db.rollback()  # Release owner snapshot before bounded public provider I/O.
    results = {key: market_data_service.get_brapi_adjusted_history(*key, body.period) for key in identities}
    failures = {f"{market}:{symbol}": result.state for (market, symbol), result in results.items()
                if not result.observations}
    if failures:
        return {"state": "UNAVAILABLE", "reason": "SOURCE_OR_COVERAGE_UNAVAILABLE", "sources": failures,
                "period": body.period, "assets": []}
    return compare_assets({key: result.observations for key, result in results.items()}, period=body.period)


@router.get("/assets/{market}/{symbol}")
def public_asset(market: str = Path(pattern=r"^B3$"),
                 symbol: str = Path(pattern=r"^[A-Z0-9]{4,8}$"),
                 period: str = Query("3mo", pattern=r"^(1mo|3mo)$"),
                 refresh: bool = Query(False),
                 current_user: UserResponseDTO = Depends(get_current_user),
                 db: Session = Depends(get_db)):
    """Admitted public facts; no Watchlist, position, or portfolio join."""
    _owner(db, current_user)
    if symbol not in ADMITTED_SYMBOLS:
        raise HTTPException(404, detail={"code": "PUBLIC_INSTRUMENT_NOT_ADMITTED"})
    db.rollback()
    result = market_data_service.get_brapi_adjusted_history(market, symbol, period, force=refresh)
    return read_public_asset(market, symbol, result)


@router.get("/radar/{market}/{symbol}")
def radar_asset(
    market: str = Path(pattern=r"^(B3|NASDAQ|NYSE|NYSE_ARCA)$"),
    symbol: str = Path(pattern=r"^[A-Z0-9][A-Z0-9.\-]{0,23}$"),
    refresh: bool = Query(False),
    current_user: UserResponseDTO = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _owner(db, current_user)
    entry = db.execute(select(watchlist_entries.c.symbol).where(
        watchlist_entries.c.user_id == current_user.id,
        watchlist_entries.c.market == market,
        watchlist_entries.c.symbol == symbol,
    )).first()
    if entry is None:
        raise HTTPException(404, detail={"code": "RADAR_ASSET_NOT_IN_OWNER_WATCHLIST"})
    if market != "B3" or symbol not in ADMITTED_SYMBOLS:
        return read_market_radar(market=market, symbol=symbol)
    db.rollback()  # Do not hold an owner read snapshot during provider I/O.
    result = market_data_service.get_brapi_adjusted_history(market, symbol, force=refresh)
    if not result.observations:
        return {**read_market_radar(market=market, symbol=symbol),
                "state": result.state, "reason": result.reason, "provider": "BRAPI_FREE"}
    return {**read_market_radar(market=market, symbol=symbol, observations=result.observations,
                                source_admitted=True),
            "provider": "BRAPI_FREE", "coverage": "OBSERVED_SESSIONS_ONLY",
            "requested_period": result.requested_range,
            "attribution": "brapi.dev"}


def _owner(db: Session, user: UserResponseDTO) -> None:
    try:
        SingleTenantUserScopeGuard().resolve(db, user.id)
    except (SmartContextOwnershipInconsistentError, SmartContextOwnershipUnavailableError):
        raise HTTPException(403, detail={"code": "MARKET_OWNER_REQUIRED"}) from None


def _definition(key: str):
    try:
        return resolve_series_by_key(RegistryKey(key))
    except ValueError:
        raise HTTPException(404, detail={"code": "MARKET_SERIES_NOT_ADMITTED"}) from None


@router.get("/indicators")
def indicators(current_user: UserResponseDTO = Depends(get_current_user), db: Session = Depends(get_db)):
    _owner(db, current_user)
    return market_registry()


@router.get("/indicators/{key}")
def indicator(key: str, days: int = Query(90),
              current_user: UserResponseDTO = Depends(get_current_user), db: Session = Depends(get_db)):
    _owner(db, current_user)
    definition = _definition(key)
    try:
        return read_market_series(db, definition.registry_key, days=days)
    except ValueError:
        raise HTTPException(422, detail={"code": "MARKET_PERIOD_INVALID"}) from None


@router.post("/indicators/{key}/refresh")
def refresh_indicator(key: str, request: Request,
                      current_user: UserResponseDTO = Depends(get_current_user),
                      db: Session = Depends(get_db)):
    if request.client is None or request.client.host not in {"127.0.0.1", "::1"}:
        raise HTTPException(403, detail={"code": "MARKET_LOCAL_ONLY"})
    _owner(db, current_user)
    definition = _definition(key)
    db.rollback()  # Release the owner read snapshot before public provider I/O.
    now = lambda: datetime.now(timezone.utc)

    def sync_state(registry_key):
        with SessionLocal() as session:
            return ExternalObservationStoreService(session, utc_clock=now).get_sync_state(registry_key)

    with market_data_service.open_bcb_sgs_client(utc_clock=now) as client:
        store = ExternalObservationStoreService(db, utc_clock=now)
        ingestion = GovernedExternalIngestionService(provider=BCBSGSAdapter(client), store=store, utc_clock=now)
        service = ManualExternalRefreshService(ingestion=ingestion, sync_state_reader=sync_state, utc_clock=now)
        try:
            result = service.refresh(ManualRefreshRequest(
                acquisition_id=uuid4().hex, registry_key=definition.registry_key,
                intent=AcquisitionIntent.ORDINARY_REFRESH, reference_date=now().date(),
            ))
        except GovernedIngestionError:
            raise HTTPException(503, detail={"code": "MARKET_REFRESH_UNAVAILABLE"}) from None
    return {"key": definition.registry_key.value, "status": result.status.value,
            "reason": result.eligibility.reason.value,
            "interval_start": result.ingestion.requested_interval.start.isoformat() if result.ingestion else None,
            "interval_end": result.ingestion.requested_interval.end.isoformat() if result.ingestion else None,
            "observations": (sum(chunk.observation_count for chunk in result.ingestion.chunk_results)
                             if result.ingestion else 0)}

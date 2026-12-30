from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pathlib import Path
import os

from backend.domains.pierre.router import router as pierre_router
from backend.domains.pierre.read_router import router as read_router
from backend.domains.pierre.governance_router import router as governance_router
from backend.api.routers.dashboard import router as dashboard_router
from backend.api.routers.auth import router as auth_router
from backend.api.routers.governance import router as api_governance_router
from backend.api.routers.data_hub import router as data_hub_router
from backend.domains.pierre.installments_router import router as installments_router
from backend.api.routers.investments import router as investments_router
from backend.api.routers.financial_health import router as financial_health_router
from backend.api.routers.planning import router as planning_router
from backend.api.routers.fire import router as fire_router
from backend.api.routers.profile import router as profile_router
from backend.api.routers.financial_context import router as financial_context_router
from backend.api.routers.wealth_home import router as wealth_home_router
from backend.api.routers.ai_assistant import router as ai_assistant_router
from backend.api.routers.patrimonial import router as patrimonial_router
from backend.api.routers.watchlist import router as watchlist_router
from backend.api.routers.monthly_budget import router as monthly_budget_router
from backend.api.routers.owned_categories import router as owned_categories_router
from backend.api.routers.recurring_expenses import router as recurring_expenses_router
from backend.api.routers.data_quality import router as data_quality_router
from backend.api.routers.market import router as market_router
from backend.api.routers.monitor import router as monitor_router
from backend.api.routers.income import router as income_router
from backend.api.routers.intelligence import router as intelligence_router
from backend.api.routers.operations_status import router as operations_status_router
from backend.application.services.market_data_service import market_data_service
from backend.domains.data_hub.upload_guard import DataHubMultipartLimitMiddleware
from backend.core.config import settings

if (Path(os.environ.get("LOCALAPPDATA", "")) / "FinAnalytics" / "migration_maintenance.lock").exists():
    raise RuntimeError("Migration maintenance is active; backend startup denied")

market_data_service.brapi_provider.configure_token(
    settings.BRAPI_API_KEY.get_secret_value() if settings.BRAPI_API_KEY else None)

app = FastAPI(title="Fin Analytics")

app.add_middleware(DataHubMultipartLimitMiddleware)

app.add_middleware(
    CORSMiddleware,
    # The desktop installation serves the browser from these local development
    # origins. A credentialed wildcard would authorize arbitrary web origins.
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)

app.include_router(auth_router, prefix="/api/v1")
app.include_router(income_router, prefix="/api/v1")
app.include_router(intelligence_router, prefix="/api/v1")
app.include_router(operations_status_router, prefix="/api/v1")

# Sprint 1 — Importação Pierre
app.include_router(pierre_router, prefix="/api/v1")

# Sprint 2 — Leitura (Read Models)
app.include_router(read_router, prefix="/api/v1")

# Sprint 3 — Parcelamentos (Proxy)
app.include_router(installments_router, prefix="/api/v1/pierre")

# Sprint 2.8 — Governança Financeira Manual
app.include_router(governance_router, prefix="/api/v1")

# Dashboard — KPIs, Pacing, Heatmap, Categorias
app.include_router(dashboard_router, prefix="/api/v1")

# API Governance (Imports & Dashboard)
app.include_router(api_governance_router, prefix="/api/v1")
app.include_router(data_hub_router, prefix="/api/v1")

# Investments
app.include_router(investments_router, prefix="/api/v1")

# Financial Health (Wealth Intelligence Lote 10.2.6)
app.include_router(financial_health_router, prefix="/api/v1")

# Goals (Wealth Intelligence Lote 10.1)
from backend.api.routers.goals import router as goals_router
app.include_router(goals_router, prefix="/api/v1")

# Planning API foundation (10.3.8-B): endpoints arrive in later microphases.
app.include_router(planning_router, prefix="/api/v1")

# FIRE API (Phase 10.4-D3): one authenticated transient analysis endpoint.
app.include_router(fire_router, prefix="/api/v1")

# Declared Profile context API (Phase 10.R2-B2).
app.include_router(profile_router, prefix="/api/v1")

# Recurring-income candidate decision API (Phase 10.R2-B4).
app.include_router(financial_context_router, prefix="/api/v1")

# Wealth Home W2: authenticated Health and owned-Goals read composition only.
app.include_router(wealth_home_router, prefix="/api/v1")
app.include_router(ai_assistant_router, prefix="/api/v1")
app.include_router(patrimonial_router, prefix="/api/v1")
app.include_router(watchlist_router, prefix="/api/v1")
app.include_router(monthly_budget_router, prefix="/api/v1")
app.include_router(owned_categories_router, prefix="/api/v1")
app.include_router(recurring_expenses_router, prefix="/api/v1")
app.include_router(data_quality_router, prefix="/api/v1")
app.include_router(market_router, prefix="/api/v1")
app.include_router(monitor_router, prefix="/api/v1")

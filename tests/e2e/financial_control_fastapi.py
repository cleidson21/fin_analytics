"""Isolated real FastAPI fixture for financial-control browser integration.

Run from the repository root with an explicit free loopback port. The process
creates only a marked disposable SQLite database and synthetic credentials.
No private dotenv, certificate, provider, or operational database is read.
"""
from __future__ import annotations

import argparse
from datetime import date, datetime, timezone
from decimal import Decimal
import json
import os
from pathlib import Path
import socket
import sys
import threading
from uuid import uuid4


EMAIL = "financial-control@example.test"
PASSWORD = "Synthetic-Only-2026!"
REVISION = os.environ.get("FIN_E2E_SCHEMA_REVISION", "c28e7b51d492")
if REVISION not in {"9f3c7d21a6b4", "c28e7b51d492", "d7a4b8c2e610", "e4b6a2c9d713", "f2c8d4a1b905"}:
    raise RuntimeError("Unsupported synthetic schema revision")


def _isolate_environment(port: int):
    # Patch before importing backend.core.config; Pydantic must never open .env.
    from pydantic_settings import BaseSettings
    original = BaseSettings.__init__

    def no_dotenv(self, *args, **kwargs):
        kwargs["_env_file"] = None
        return original(self, *args, **kwargs)

    BaseSettings.__init__ = no_dotenv
    for key in tuple(os.environ):
        if key.endswith(("_API_KEY", "_TOKEN", "_SECRET", "_PASSWORD")) or key.startswith(
            ("LOCAL_LEDGER_", "PLANNING_", "GEMINI_", "OPENAI_", "BRAPI_", "PIERRE_", "MYPROFIT_", "GOOGLE_")
        ):
            os.environ.pop(key, None)

    from backend.database.disposable import create_disposable_root, require_disposable_sqlite_path
    root = create_disposable_root()
    db_path = root.path / "financial-control.sqlite"
    marker = root.path / "installation.json"
    certificate = root.path / "certificate.json"
    marker.write_text(json.dumps({"installation_id": str(uuid4()), "generation": str(uuid4())}), encoding="utf-8")
    os.environ.update(
        DATABASE_URL=f"sqlite+aiosqlite:///{db_path.as_posix()}",
        ENVIRONMENT="development", JWT_SECRET="synthetic-financial-control-jwt-secret",
        PIERRE_API_KEY="synthetic-financial-control-pierre-key", LOCAL_LEDGER_ENABLED="true",
        LOCAL_LEDGER_CERTIFICATE_FILE=str(certificate), LOCAL_LEDGER_INSTALLATION_FILE=str(marker),
        LOCAL_LEDGER_HEALTH_CERTIFICATE_FILE="", LOCAL_LEDGER_HEALTH_ISSUANCE_ENABLED="false",
        PLANNING_HEALTH_READ_ONLY_ENABLED="false", YFINANCE_ENABLED="false",
        # Disposable process only: the operational Data Hub gate is never opened outside this fixture.
        DATA_HUB_CONFIRMATION_ENABLED="true" if REVISION == "f2c8d4a1b905" else "false",
    )
    wakeup = threading.local()
    socketpair = socket.socketpair

    def local_pair(*args, **kwargs):
        wakeup.active = True
        try:
            return socketpair(*args, **kwargs)
        finally:
            wakeup.active = False

    socket.socketpair = local_pair

    def deny_external(event, arguments):
        if event == "sqlite3.connect":
            require_disposable_sqlite_path(arguments[0])
        if event == "socket.connect":
            address = arguments[1]
            if getattr(wakeup, "active", False) or (
                isinstance(address, tuple) and address[:2] == ("127.0.0.1", port)
            ):
                return
            raise RuntimeError("External transport prohibited in synthetic FastAPI fixture")
        if event == "socket.getaddrinfo" and arguments[0] not in {"127.0.0.1", "localhost"}:
            raise RuntimeError("External name resolution prohibited in synthetic FastAPI fixture")

    sys.addaudithook(deny_external)
    return db_path, certificate


def _migrate_and_seed(db_path: Path, certificate: Path):
    from alembic import command
    from alembic.config import Config
    from sqlalchemy import create_engine

    from backend.core.config import settings
    from backend.database.session import SessionLocal
    from backend.domain.enums.provider_type import ProviderType
    from backend.domain.enums.user_role import UserRole
    from backend.domains.pierre.models import Account, Category, Transaction
    from backend.infrastructure.persistence.models.sync_log import SyncLogModel, SyncStatus
    from backend.infrastructure.persistence.models.user import UserModel
    from backend.infrastructure.persistence.models.wealth.asset import AssetModel
    from backend.infrastructure.persistence.models.wealth.portfolio_snapshot import PortfolioSnapshotModel
    from backend.infrastructure.persistence.models.wealth.position_snapshot import PositionSnapshotModel
    from backend.infrastructure.security.password_hasher import PasswordHasher
    from scripts.certify_local_ledger import envelope, issue_certificate, reviewed_inventory

    # The established synthetic hybrid chain resolves Core/Pierre's old shared
    # table names before the official revisions. Never target the live DB.
    config = Config("alembic.ini")
    engine = create_engine(f"sqlite:///{db_path.as_posix()}")
    SyncLogModel.__table__.create(engine)
    command.upgrade(config, "08aabd3f3f30")
    with engine.begin() as connection:
        for table in ("transactions", "accounts", "categories"):
            connection.exec_driver_sql(f"DROP TABLE {table}")
    command.upgrade(config, "8a1fe46d6dcc")
    legacy = Path("database/migrations/016_governance_sprint28.sql").read_text(encoding="utf-8")
    with engine.begin() as connection:
        connection.connection.driver_connection.executescript(legacy)
    command.upgrade(config, REVISION)
    with engine.begin() as connection:
        actual = connection.exec_driver_sql("SELECT version_num FROM alembic_version").scalar_one()
        if actual != REVISION or connection.exec_driver_sql("PRAGMA quick_check").scalar_one() != "ok":
            raise RuntimeError("Synthetic migration failed validation")
        if connection.exec_driver_sql("PRAGMA foreign_key_check").first() is not None:
            raise RuntimeError("Synthetic foreign key failure")
    engine.dispose()

    now = date.today()
    owner = uuid4()
    with SessionLocal() as db:
        db.add(UserModel(id=owner, email=EMAIL, name="Synthetic financial control",
                         hashed_password=PasswordHasher().hash_password(PASSWORD),
                         is_active=True, is_verified=True, role=UserRole.VIEWER,
                         created_at=datetime.now(timezone.utc)))
        db.add(Account(provider="pierre", external_id="synthetic-account", name="Synthetic account", type="BANK"))
        db.add(Category(provider="pierre", name="Synthetic services"))
        for offset in (3, 2, 1):
            index = now.year * 12 + now.month - 1 - offset
            db.add(Transaction(
                provider="pierre", external_id=f"recurring-{offset}",
                account_provider="pierre", account_external_id="synthetic-account",
                description="Synthetic monthly service", category="Synthetic services",
                amount=Decimal("10.00"), currency="BRL", date=datetime(index // 12, index % 12 + 1, 5),
                status="POSTED", type="DEBIT", manual_transaction=False,
                governance_status="CLASSIFIED", economic_classification="SAIDA",
            ))
        db.add(Transaction(
            provider="pierre", external_id="observed-installment", account_provider="pierre",
            account_external_id="synthetic-account", description="Synthetic observed installment",
            category="Synthetic services", amount=Decimal("31.25"), currency="BRL",
            date=datetime(now.year, now.month, 5), status="POSTED", type="DEBIT",
            manual_transaction=False, governance_status="CLASSIFIED", economic_classification="SAIDA",
            installment_number=2, total_installments=4,
        ))
        for number in range(1, 27):
            db.add(Transaction(
                provider="pierre", external_id=f"extra-installment-{number:02d}",
                account_provider="pierre", account_external_id="synthetic-account",
                description=f"Synthetic extra installment {number:02d}",
                category="Synthetic services", amount=Decimal("5.00"), currency="BRL",
                date=datetime(now.year, now.month, 4), status="POSTED", type="DEBIT",
                manual_transaction=False, governance_status="CLASSIFIED",
                economic_classification="SAIDA", installment_number=1,
                total_installments=None if number == 26 else 2,
            ))
        observed_at = datetime(now.year, now.month, 1)
        db.add_all([
            SyncLogModel(id="synthetic-evolution-run", user_id=str(owner),
                         provider=ProviderType.MYPROFIT_EVOLUCAO, status=SyncStatus.SUCCESS,
                         start_time=observed_at, end_time=observed_at),
            SyncLogModel(id="synthetic-assets-run", user_id=str(owner),
                         provider=ProviderType.MYPROFIT_ATIVOS, status=SyncStatus.SUCCESS,
                         start_time=observed_at, end_time=observed_at),
            SyncLogModel(id="synthetic-review-run", user_id=str(owner),
                         provider=ProviderType.MYPROFIT_PROVENTOS, status=SyncStatus.RUNNING,
                         start_time=observed_at, provider_metadata={
                             "source_sha256": "a" * 64,
                             "parse_report": {"total_rows": 2},
                             "staging_rows": [{"synthetic_only": True}]}),
            SyncLogModel(id="foreign-review-run", user_id=str(uuid4()),
                         provider=ProviderType.MYPROFIT_PROVENTOS, status=SyncStatus.RUNNING,
                         start_time=observed_at),
        ])
        asset = AssetModel(ticker="SYNTHETIC3", asset_class="STOCK", currency="BRL",
                           source="MYPROFIT_IMPORT")
        product = AssetModel(ticker="Synthetic RDB Pós 100% CDI", asset_class="FIXED_INCOME",
                             currency="BRL", source="MYPROFIT_IMPORT")
        db.add_all([asset, product])
        db.flush()
        db.add(PortfolioSnapshotModel(account_id="synthetic-portfolio", reference_month=now.strftime("%Y-%m"),
                                      patrimonio=Decimal("1000.00"), source_type=ProviderType.MYPROFIT_EVOLUCAO.value,
                                      run_id="synthetic-evolution-run", created_at=observed_at,
                                      updated_at=observed_at))
        db.add(PositionSnapshotModel(account_id="synthetic-portfolio", asset_id=asset.id,
                                     reference_date=now.replace(day=1).isoformat(), quantity=Decimal("2"),
                                     current_value=Decimal("250.00"), source_type=ProviderType.MYPROFIT_ATIVOS.value,
                                     run_id="synthetic-assets-run"))
        db.add(PositionSnapshotModel(account_id="synthetic-portfolio", asset_id=product.id,
                                     reference_date=now.replace(day=1).isoformat(), quantity=Decimal("1"),
                                     current_value=None, source_type=ProviderType.MYPROFIT_ATIVOS.value,
                                     run_id="synthetic-assets-run"))
        db.commit()
        review = reviewed_inventory(db)
        review["connection_evidence"] = "Synthetic fixture connection only"
        review["account_confirmations"] = [
            {**account, "evidence": "Synthetic fixture account only"}
            for account in review["inventory"]["accounts"]
        ]
        issued = issue_certificate(db, review, days=1, capabilities={"read", "governance.write"})
        certificate.write_text(json.dumps(envelope(issued)), encoding="utf-8")
    return settings


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, required=True)
    parser.add_argument("--frontend-port", type=int, default=3100)
    args = parser.parse_args()
    if not 1024 <= args.port <= 65535 or not 1024 <= args.frontend_port <= 65535:
        raise SystemExit("Use an explicit unprivileged loopback port")
    db_path, certificate = _isolate_environment(args.port)
    _migrate_and_seed(db_path, certificate)
    from backend.main import app
    from fastapi import Depends
    from backend.api.dependencies.auth import get_current_user
    from backend.database.session import SessionLocal
    from sqlalchemy import text

    @app.get("/__e2e/evolution-revisions", include_in_schema=False)
    def synthetic_revision_counts(current_user=Depends(get_current_user)):
        """Fixture-only persistence evidence; never mounted in the production app."""
        with SessionLocal() as db:
            if REVISION == "9f3c7d21a6b4":
                return {"schema": REVISION, "count": 0, "actions": []}
            rows = db.execute(text("SELECT decision FROM portfolio_evolution_revisions "
                                   "WHERE owner_id = :owner ORDER BY id"),
                              {"owner": current_user.id.hex}).scalars().all()
            return {"schema": REVISION, "count": len(rows), "actions": rows}

    @app.post("/__e2e/d7-series", include_in_schema=False)
    def seed_synthetic_d7_series(current_user=Depends(get_current_user)):
        """One-time 52-month fixture for the real FastAPI/Next D7 browser journey."""
        if REVISION not in {"d7a4b8c2e610", "e4b6a2c9d713", "f2c8d4a1b905"}:
            from fastapi import HTTPException
            raise HTTPException(409, detail={"code": "D7_SCHEMA_PENDING"})
        from backend.infrastructure.persistence.models.sync_log import SyncLogModel
        from backend.infrastructure.persistence.models.wealth.portfolio_snapshot import PortfolioSnapshotModel
        from backend.integrations.myprofit.parser import MyProfitParser
        from fastapi import HTTPException

        month_names = ("Jan", "Fev", "Mar", "Abr", "Mai", "Jun", "Jul", "Ago", "Set", "Out", "Nov", "Dez")
        now = date.today()
        end_index = now.year * 12 + now.month - 1
        months = [(index // 12, index % 12 + 1) for index in range(end_index - 51, end_index + 1)]

        def csv_for(changed: bool, later: bool = False) -> bytes:
            lines = ["Data;Patrimônio"]
            for offset, (year, month) in enumerate(months):
                value = 1000 + offset * 10 + (25 if changed and offset >= 45 else 0)
                if later and offset == 51:
                    value += 1
                lines.append(f"{month_names[month - 1]}-{year};R$ {value},00")
            return ("\n".join(lines) + "\n").encode("utf-8")

        old_csv, new_csv, later_csv = csv_for(False), csv_for(True), csv_for(True, True)
        staging, report = MyProfitParser(old_csv).parse_evolucao()
        if len(staging) != 52 or report["errors"] or report["warnings"]:
            raise RuntimeError("Synthetic D7 source failed parser validation")
        with SessionLocal() as db:
            old_run = db.get(SyncLogModel, "synthetic-evolution-run")
            if old_run is None or old_run.user_id != str(current_user.id):
                raise HTTPException(403, detail={"code": "SYNTHETIC_OWNER_REQUIRED"})
            active = db.query(PortfolioSnapshotModel).filter_by(account_id="synthetic-portfolio").all()
            if len(active) != 1:
                raise HTTPException(409, detail={"code": "SYNTHETIC_ALREADY_SEEDED"})
            old_run.provider_metadata = {
                "source_type": "MYPROFIT_EVOLUCAO",
                "staging_rows": json.loads(json.dumps(staging, default=str)),
                "parse_report": report,
                "declarations": {},
            }
            current = active[0]
            known_at = datetime(now.year, now.month, 1)
            for offset, (year, month) in enumerate(months):
                reference_month = f"{year:04d}-{month:02d}"
                value = Decimal(1000 + offset * 10)
                if current.reference_month == reference_month:
                    current.patrimonio = value
                    current.updated_at = known_at
                else:
                    db.add(PortfolioSnapshotModel(
                        account_id="synthetic-portfolio", reference_month=reference_month,
                        patrimonio=value, source_type="MYPROFIT_EVOLUCAO",
                        run_id=old_run.id, created_at=known_at, updated_at=known_at,
                    ))
            db.commit()
        return {"old_run_id": "synthetic-evolution-run", "old_csv": old_csv.decode(),
                "new_csv": new_csv.decode(), "later_csv": later_csv.decode(),
                "months": 52, "changed_months": 7}

    @app.get("/__e2e/d7-state", include_in_schema=False)
    def synthetic_d7_state(current_user=Depends(get_current_user)):
        """Return only synthetic counts, scoped to the fixture's authenticated owner."""
        from backend.infrastructure.persistence.models.sync_log import SyncLogModel
        from backend.infrastructure.persistence.models.wealth.evolution_regularization import (
            MyProfitEvolutionEvidenceBindingModel, PortfolioEvolutionBaselineRowModel,
        )
        from backend.infrastructure.persistence.models.wealth.portfolio_snapshot import PortfolioSnapshotModel
        from backend.application.services.planning_portfolio_source_resolver import PlanningPortfolioSourceResolver
        from fastapi import HTTPException

        with SessionLocal() as db:
            old_run = db.get(SyncLogModel, "synthetic-evolution-run")
            if old_run is None or old_run.user_id != str(current_user.id):
                raise HTTPException(403, detail={"code": "SYNTHETIC_OWNER_REQUIRED"})
            active = db.query(PortfolioSnapshotModel).filter_by(account_id="synthetic-portfolio").all()
            archive = db.query(PortfolioEvolutionBaselineRowModel).filter_by(owner_id=current_user.id).all()
            bindings = db.query(MyProfitEvolutionEvidenceBindingModel).filter_by(owner_id=current_user.id).count()
            try:
                resolved = PlanningPortfolioSourceResolver().history(db, current_user.id, date.today())
                scope_diagnostic = sorted({fact.provenance.account_id for fact in resolved})
            except Exception as error:
                scope_diagnostic = type(error).__name__
            return {"active_months": len(active), "archived_months": len(archive),
                    "archived_previous_runs": sorted({row.previous_run_id for row in archive}),
                    "bound_documents": bindings,
                    "old_run_has_recorded_sha": "source_sha256" in (old_run.provider_metadata or {}),
                    "scope_diagnostic": scope_diagnostic}
    from backend.application.services.market_data_service import market_data_service
    from backend.domains.market.technical import DailyPrice
    from backend.integrations.brapi.provider import BrapiHistory
    from fastapi.middleware.cors import CORSMiddleware
    import uvicorn
    # This process is synthetic: provider observations are local fixtures and
    # external sockets remain blocked by the audit hook above.
    def synthetic_brapi(market, symbol, period="3mo", *, force=False):
        observed = datetime.now(timezone.utc)
        return BrapiHistory("AVAILABLE", tuple(DailyPrice(
            market, symbol, "BRL", "ADJUSTED", date(observed.year, observed.month, day),
            Decimal(value), observed, "BRAPI_FREE")
            for day, value in ((1, "10.00"), (2, "10.50"), (3, "11.00"))),
            requested_range=period)
    market_data_service.get_brapi_adjusted_history = synthetic_brapi
    # Fixture-only addition: the existing visual runner uses 3100. Production
    # CORS settings and frontend runner files remain untouched.
    app.add_middleware(CORSMiddleware, allow_origins=[f"http://127.0.0.1:{args.frontend_port}"],
                       allow_credentials=True, allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
                       allow_headers=["Authorization", "Content-Type"])
    print(f"SYNTHETIC_FINANCIAL_CONTROL_READY port={args.port} schema={REVISION}", flush=True)
    uvicorn.run(app, host="127.0.0.1", port=args.port, access_log=False, log_level="warning")


if __name__ == "__main__":
    main()

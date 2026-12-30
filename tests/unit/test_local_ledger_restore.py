"""Mounted HTTP + real JWT/financial guards, synthetic SQLite and fake Pierre only."""
import json
import os
import socket
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from importlib import import_module
from pathlib import Path
from types import SimpleNamespace
from threading import Barrier
from uuid import UUID, uuid4

from alembic.migration import MigrationContext
from alembic.operations import Operations
from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine, event, select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.orm import sessionmaker

from backend.api.dependencies import auth, legacy_financial, ledger_import_history
from backend.api.dependencies.database import get_db_session
from backend.api.routers import financial_health
from backend.application.services.local_ledger_scope import CAPABILITIES, inventory
from backend.core.config import settings
from backend.domain.enums.user_role import UserRole
from backend.domains.pierre import pipeline
from backend.domains.pierre.models import Account, Category, GovernanceAuditLog, LegacyBase, Transaction
from backend.domains.pierre.monetary import LedgerMoneyResolver
from backend.domains.pierre.repository import AccountRepository, TransactionRepository
from backend.infrastructure.persistence.models.sync_log import SyncLogModel, SyncStatus
from backend.infrastructure.persistence.models.user import UserModel
from backend.infrastructure.security.jwt_service import JWTService
from backend.main import app
from scripts.certify_local_ledger import envelope, issue_certificate, reviewed_inventory, main as certify_main

OWNER = UUID("00000000-0000-0000-0000-000000009101")
OTHER = UUID("00000000-0000-0000-0000-000000009102")
SECRET = "synthetic-local-ledger-test-secret-not-real"


def user(uid):
    return UserModel(id=uid, email=f"synthetic-{uid.int}@example.test", name="Synthetic",
                     hashed_password="unusable", is_active=True, is_verified=True,
                     role=UserRole.VIEWER, created_at=datetime(2026, 1, 1))


def raw(txid, amount="0.10"):
    return {"id": txid, "account_id": "account-a", "account_name": "Reviewed A", "account_type": "BANK",
            "description": "Synthetic RAW", "amount": Decimal(amount), "currency_code": "BRL",
            "date": "2026-01-12T00:00:00", "status": "POSTED", "type": "DEBIT", "category": "New category"}


def apply_pierre_revision(connection, module):
    revision = import_module(f"backend.database.migrations.versions.{module}")
    with Operations.context(MigrationContext.configure(connection)):
        revision.upgrade()


AUDIT_REPAIR = "a8c42e0f135d_allow_customization_audit_action"


@pytest.fixture
def ledger(tmp_path, monkeypatch, request):
    path = tmp_path / "synthetic.db"
    engine = create_engine(f"sqlite:///{path.as_posix()}", connect_args={"check_same_thread": False})
    event.listen(engine, "connect", lambda conn, _: conn.execute("PRAGMA foreign_keys=ON"))
    if getattr(request, "param", None) == "legacy_audit":
        with engine.begin() as conn:
            apply_pierre_revision(conn, "8a1fe46d6dcc_initial_pierre_schema")
            legacy_governance = Path("database/migrations/016_governance_sprint28.sql").read_text(encoding="utf-8")
            for statement in legacy_governance.split(";"):
                if statement.strip():
                    conn.exec_driver_sql(statement)
            apply_pierre_revision(conn, "19ae237d6c44_add_pierre_transaction_customization")
    else:
        LegacyBase.metadata.create_all(engine)
    UserModel.__table__.create(engine)
    SyncLogModel.__table__.create(engine)
    sessions = sessionmaker(bind=engine)
    with sessions() as db:
        # Prove the actual opened destination, independently of URL settings.
        actual = db.connection().exec_driver_sql("PRAGMA database_list").fetchone()[2]
        assert os.path.normcase(actual) == os.path.normcase(str(path.resolve()))
        db.add(user(OWNER))
        db.add_all([Account(provider="pierre", external_id="account-a", name="Reviewed A", type="BANK"),
                    Account(provider="pierre", external_id="account-b", name="Reviewed B", type="BANK"),
                    Category(provider="pierre", name="Existing category")])
        db.flush()
        db.add(Transaction(provider="pierre", external_id="existing", account_provider="pierre",
                           account_external_id="account-a", description="Previous RAW", amount=Decimal("17.10"),
                           currency="BRL", date=datetime(2026, 1, 12), status="POSTED", type="DEBIT",
                           manual_transaction=False, governance_status="CLASSIFIED", economic_classification="IGNORAR",
                           notes="Keep governance", investment_name="Synthetic", original_description="Keep original"))
        db.flush()
        db.add(GovernanceAuditLog(provider="pierre", external_id="existing", action="CREATE_CLASSIFICATION",
                                 after_json='{"governance_status":"CLASSIFIED","economic_classification":"IGNORAR"}',
                                 changed_at=datetime(2026, 1, 12), changed_by=None))
        db.commit()
    marker = tmp_path / "installation.json"
    marker.write_text(json.dumps({"installation_id": str(uuid4()), "generation": str(uuid4())}), encoding="utf-8")
    cert_path = tmp_path / "certificate.json"
    for key, value in {
        "JWT_SECRET": SECRET, "PIERRE_API_KEY": "synthetic-provider-credential",
        "ENVIRONMENT": "development", "LOCAL_LEDGER_ENABLED": True,
        "LOCAL_LEDGER_CERTIFICATE_FILE": str(cert_path), "LOCAL_LEDGER_INSTALLATION_FILE": str(marker),
    }.items():
        monkeypatch.setattr(settings, key, value)
    with sessions() as db:
        review = reviewed_inventory(db)
        review["connection_evidence"] = "Owner explicitly reviewed synthetic connection"
        review["account_confirmations"] = [{**a, "evidence": "Owner explicitly reviewed synthetic account"}
                                            for a in review["inventory"]["accounts"]]
        cert = issue_certificate(db, review, days=30, capabilities=set(CAPABILITIES) - {"health.goal_budget.read"})

    def save_cert(value=cert):
        cert_path.write_text(json.dumps(envelope(value)), encoding="utf-8")
    save_cert()
    monkeypatch.setattr(legacy_financial, "SessionLocal", sessions)
    monkeypatch.setattr(ledger_import_history, "SessionLocal", sessions)
    async_engine = create_async_engine(f"sqlite+aiosqlite:///{path.as_posix()}")
    async_sessions = async_sessionmaker(async_engine, expire_on_commit=False)

    async def auth_db():
        async with async_sessions() as db:
            yield db
    monkeypatch.setattr(app, "dependency_overrides", {get_db_session: auth_db})
    assert auth.get_current_user not in app.dependency_overrides
    assert legacy_financial.require_certified_legacy_financial_scope not in app.dependency_overrides
    state = SimpleNamespace(payload={"success": True, "data": [raw("existing", "12.34"), raw("new")]},
                            calls=[], date_requests=[], failure=None, hook=None)

    class FakePierre:
        def __init__(self):
            state.calls.append("constructed")
        async def get_transactions(self, *_args, **_kwargs):
            state.calls.append("fetched")
            state.date_requests.append((_args, _kwargs))
            if state.hook:
                state.hook()
            if state.failure:
                raise state.failure
            return state.payload
    monkeypatch.setattr(pipeline, "PierreConnector", FakePierre)
    monkeypatch.setattr(socket, "create_connection", lambda *_a, **_k: pytest.fail("Network forbidden"))

    def snapshot():
        with sqlite3.connect(f"file:{path.as_posix()}?mode=ro", uri=True) as db:
            return tuple(db.iterdump())
    token = JWTService(SECRET, 60, 7).create_access_token(OWNER)
    # Use the real issuer's public contract (same as existing credential suites).
    if not isinstance(token, str):
        raise AssertionError("Unexpected JWT issuer output")
    with TestClient(app, raise_server_exceptions=False) as client:
        yield SimpleNamespace(client=client, sessions=sessions, path=path, marker=marker,
                              cert_path=cert_path, cert=cert, save_cert=save_cert, state=state,
                              snapshot=snapshot, review=review, headers={"Authorization": f"Bearer {token}"})
        client.portal.call(async_engine.dispose)
    engine.dispose()


IMPORTS = ("/api/v1/pierre/import", "/api/v1/dashboard/import-pierre")


def import_request(ledger, endpoint):
    dates = {"start_date": "2026-01-01", "end_date": "2026-01-31"}
    return ledger.client.post(endpoint, headers=ledger.headers,
                              **({"json": dates} if endpoint.endswith("/import") else {"params": dates}))


@pytest.mark.parametrize("ledger", ["legacy_audit"], indirect=True)
def test_fin02_customization_patch_with_migrated_legacy_audit_check(ledger):
    purchase = {**raw("pending-purchase", "35.00"), "status": "PENDING",
                "category": "Oficina", "original_description": "Comprovante da fonte"}
    ledger.state.payload["data"] = [purchase]
    assert import_request(ledger, IMPORTS[0]).status_code == 200
    path = "/api/v1/governance/transactions/pierre/pending-purchase"
    route = path + "/customization"
    before = ledger.client.patch(path + "/classify", headers=ledger.headers,
                                 json={"economic_classification": "SAIDA"}).json()
    patch = {"expected_revision": 0, "custom_description": "Oficina personalizada"}
    engine = ledger.sessions.kw["bind"]
    audit_errors = []

    def capture_error(context):
        audit_errors.append(context.original_exception.sqlite_errorname)

    event.listen(engine, "handle_error", capture_error)
    try:
        assert ledger.client.patch(route, headers=ledger.headers, json=patch).status_code == 500
    finally:
        event.remove(engine, "handle_error", capture_error)
    assert audit_errors == ["SQLITE_CONSTRAINT_CHECK"]

    def detail():
        response = ledger.client.get(path, headers=ledger.headers)
        assert response.status_code == 200, response.text
        return response.json()

    before_repair = detail()
    assert before_repair["customization"]["revision"] == 0 and len(before_repair["history"]) == 1
    with engine.begin() as conn:
        apply_pierre_revision(conn, AUDIT_REPAIR)
        conn.exec_driver_sql("""
            CREATE TRIGGER force_audit_failure BEFORE INSERT ON governance_audit_log
            WHEN NEW.action='UPDATE_CUSTOMIZATION' BEGIN SELECT RAISE(ABORT, 'synthetic'); END
        """)
    assert ledger.client.patch(route, headers=ledger.headers, json=patch).status_code == 500
    assert detail() == before_repair
    with engine.begin() as conn:
        conn.exec_driver_sql("DROP TRIGGER force_audit_failure")

    saved = ledger.client.patch(route, headers=ledger.headers, json=patch)
    assert saved.status_code == 200, saved.text
    current = detail()
    assert {key: value for key, value in current["raw"].items() if key != "account_name"} == {
        key: value for key, value in before["raw"].items() if key != "account_name"}
    assert current["raw"]["account_name"] == "Reviewed A"
    assert current["governance"] == before["governance"]
    assert current["raw"]["status"] == "PENDING"
    assert current["customization"]["custom_category"] is None
    assert current["customization"]["effective_category"] == "Oficina"
    assert current["customization"]["effective_description"] == "Oficina personalizada"
    assert current["customization"]["revision"] == 1
    assert [item["action"] for item in current["history"]] == ["UPDATE_CUSTOMIZATION", "CREATE_CLASSIFICATION"]
    assert current["history"][0]["after_json"]["revision"] == 1
    ledger.state.payload["data"] = [{**purchase, "description": "Descrição RAW atualizada"}]
    assert import_request(ledger, IMPORTS[0]).status_code == 200
    refreshed = detail()
    assert refreshed["customization"] == current["customization"]
    assert refreshed["history"] == current["history"]
    assert refreshed["raw"]["description"] == "Descrição RAW atualizada"
    assert refreshed["raw"]["monetary"] == current["raw"]["monetary"]


def test_fin02_b_customization_survives_import_fin01_and_read_models(ledger, monkeypatch):
    activate_synthetic_account_currency(ledger)
    monkeypatch.setattr(financial_health, "SessionLocal", ledger.sessions)
    with ledger.sessions.begin() as db:
        db.add_all([Category(provider=namespace, name="Alimentação") for namespace in ("pierre", "PIERRE")])
    initial = {**raw("international", "17.85"), "currency_code": "USD", "amount_in_account_currency": "103.90",
               "status": "PENDING", "category": "Outros", "original_description": "Original da fonte"}
    ledger.state.payload["data"] = [initial, {**raw("international-tax", "1.20"), "category": "IOF"}]
    assert import_request(ledger, IMPORTS[0]).status_code == 200
    root = "/api/v1/governance/transactions/pierre/international"
    customize = root + "/customization"

    def get(path, **params):
        response = ledger.client.get(f"/api/v1/{path}", headers=ledger.headers, params=params)
        assert response.status_code == 200, response.text
        return response.json()

    def patch(path, **payload):
        response = ledger.client.patch(path, headers=ledger.headers, json=payload)
        assert response.status_code == 200, response.text
        return response.json()

    original = get("governance/transactions/pierre/international")
    assert original["customization"]["revision"] == 0
    assert original["raw"]["monetary"]["status"] == "PROVISIONAL"
    edit = patch(customize, expected_revision=0, custom_description="  Café de teste  ",
                 custom_category={"provider": "PIERRE", "name": "Alimentação"})
    assert {k: v for k, v in edit["raw"].items() if k != "account_name"} == {
        k: v for k, v in original["raw"].items() if k != "account_name"}
    assert edit["governance"] == original["governance"]
    assert edit["customization"] == {
        "revision": 1, "custom_description": "Café de teste", "custom_category": {"provider": "PIERRE", "name": "Alimentação"},
        "effective_description": "Café de teste", "effective_category": "Alimentação",
        "description_source": "USER_OVERRIDE", "category_source": "USER_OVERRIDE",
    }
    event_data = get("governance/transactions/pierre/international/history")[0]
    assert event_data["before_json"] == {"revision": 0, "source": "RAW", "custom_description": None, "custom_category": None}
    assert (event_data["after_json"]["revision"], event_data["action"], event_data["changed_by"]) == (1, "UPDATE_CUSTOMIZATION", str(OWNER))
    assert ledger.client.post(f"{root}/rollback/{event_data['id']}", headers=ledger.headers).status_code == 404

    classified = patch(root + "/classify", economic_classification="SAIDA", notes="Nota governada", investment_name="Vínculo anterior")
    patch("/api/v1/governance/transactions/pierre/international-tax/classify", economic_classification="SAIDA")
    assert classified["customization"] == edit["customization"]
    assert get("financial-health/cashflow", reference_month="2026-01")["total_expense"] == "105.10"
    assert import_request(ledger, IMPORTS[1]).json()["skipped"] == 2
    # An updated source status without a current amount still fails closed for FIN-01.
    posted = {**initial, "status": "POSTED", "description": "Nova descrição RAW", "category": "Atualizada"}
    posted.pop("amount_in_account_currency")
    ledger.state.payload["data"] = [posted]
    assert import_request(ledger, IMPORTS[1]).status_code == 200
    assert get("financial-health/cashflow", reference_month="2026-01")["total_expense"] is None
    ledger.state.payload["data"] = [{**posted, "amount_in_account_currency": "104.10"}]
    assert import_request(ledger, IMPORTS[0]).status_code == 200
    listed = get("governance/transactions", q="CAFE", effective_category="Alimentação", page_size=1)
    assert listed["total"] == 1
    assert get("governance/transactions", category="Atualizada")["total"] == 1
    assert listed["items"][0]["customization"] == edit["customization"]
    assert listed["items"][0]["raw"]["status"] == "POSTED"
    assert listed["items"][0]["raw"]["monetary"]["source"] == "PIERRE_ACCOUNT_AMOUNT"
    assert get("governance/summary", q="CAFE", effective_category="Alimentação")["total_saida"] == 104.1
    assert get("governance/summary", q="não há")["total_saida"] == 0
    assert get("financial-health/cashflow", reference_month="2026-01")["total_expense"] == "105.30"
    assert {item["category"]: item["total"] for item in get("dashboard/categories", month="2026-01")} == {
        "Alimentação": 104.1, "IOF": 1.2,
    }
    assert {item["category"]: item["expense_total"] for item in get("financial-health/categories", reference_month="2026-01")["categories"]} == {
        "Alimentação": "104.10", "IOF": "1.20",
    }

    # Independent API/DB sessions observe the stored revision and return to current RAW on removal.
    removed = patch(customize, expected_revision=1, custom_description=None)
    assert removed["customization"]["effective_description"] == "Nova descrição RAW"
    assert removed["customization"]["custom_category"]["provider"] == "PIERRE"
    assert removed["governance"] == classified["governance"]
    changed_namespace = patch(customize, expected_revision=2, custom_category={"provider": "pierre", "name": "Alimentação"})
    assert changed_namespace["customization"]["custom_category"]["provider"] == "pierre"
    assert get("dashboard/categories", month="2026-01")[0]["category"] == "Alimentação"
    cleared = patch(customize, expected_revision=3, custom_category=None)
    assert cleared["customization"]["effective_category"] == "Atualizada"
    assert cleared["governance"] == classified["governance"]
    rows = {row["external_id"]: row for row in get("transactions")}
    assert rows["international"]["customization"] == cleared["customization"]
    assert rows["international-tax"]["customization"]["revision"] == 0
    events = get("governance/transactions/pierre/international/history")
    classification_event = next(event for event in events if event["action"] == "CREATE_CLASSIFICATION")
    restored = ledger.client.post(f"{root}/rollback/{classification_event['id']}", headers=ledger.headers)
    assert restored.status_code == 200
    assert restored.json()["customization"] == cleared["customization"]


@pytest.mark.parametrize("payload", [
    {"custom_description": " "}, {"custom_description": "x\nx"}, {"custom_description": "a" * 201},
    {"custom_category": {"name": "Existing category"}}, {"custom_category": {"name": "Inexistente", "provider": "pierre"}},
    {"custom_category": {"name": "Existing category", "provider": "other"}}, {"amount": "100.00"},
    {"economic_classification": "SAIDA"}, {}, {"expected_revision": True, "custom_description": "Texto"},
])
def test_fin02_b_invalid_patches_are_rejected_without_write(ledger, payload):
    path = "/api/v1/governance/transactions/pierre/existing/customization"
    before = ledger.snapshot()
    assert ledger.client.patch(path, headers=ledger.headers, json={"expected_revision": 0, **payload}).status_code == 422
    assert ledger.snapshot() == before


def test_fin02_b_separate_writers_conflict_and_audit_is_atomic(ledger, monkeypatch):
    path = "/api/v1/governance/transactions/pierre/existing/customization"
    start = Barrier(2, timeout=10)

    def write(description):
        start.wait()
        return ledger.client.patch(path, headers=ledger.headers, json={"expected_revision": 0, "custom_description": description})

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(write, ("Sessão A", "Sessão B")))
    assert sorted(result.status_code for result in results) == [200, 409]
    stored = next(result.json()["customization"] for result in results if result.status_code == 200)
    assert stored["revision"] == 1
    with ledger.sessions() as db:
        assert db.get(Transaction, ("pierre", "existing")).custom_description == stored["custom_description"]
        assert db.query(GovernanceAuditLog).filter_by(action="UPDATE_CUSTOMIZATION").count() == 1
    before = ledger.snapshot()
    no_op = ledger.client.patch(path, headers=ledger.headers, json={"expected_revision": 1, "custom_description": stored["custom_description"]})
    assert no_op.status_code == 200 and ledger.snapshot() == before

    def audit_error(*_args):
        raise RuntimeError("Synthetic audit failure")

    event.listen(GovernanceAuditLog, "before_insert", audit_error)
    try:
        assert ledger.client.patch(path, headers=ledger.headers, json={"expected_revision": 1, "custom_description": None}).status_code == 500
    finally:
        event.remove(GovernanceAuditLog, "before_insert", audit_error)
    assert ledger.snapshot() == before


def test_fin02_b_history_and_writes_require_their_own_capabilities(ledger):
    root = "/api/v1/governance/transactions/pierre/existing"
    payload = {"expected_revision": 0, "custom_description": "Texto sintético"}
    assert ledger.client.patch(root + "/customization", headers=ledger.headers, json=payload).status_code == 200
    ledger.save_cert(ledger.cert.model_copy(update={"capabilities": frozenset({"read"})}))
    before = ledger.snapshot()
    assert ledger.client.patch(root + "/customization", headers=ledger.headers, json=payload).status_code == 403
    assert ledger.client.get(root + "/history", headers=ledger.headers).status_code == 403
    detail = ledger.client.get(root, headers=ledger.headers)
    assert detail.status_code == 200 and detail.json()["customization"]["custom_description"] == "Texto sintético"
    assert detail.json()["history_available"] is False
    assert all(entry["action"] != "UPDATE_CUSTOMIZATION" for entry in detail.json()["history"])
    assert ledger.snapshot() == before
    ledger.save_cert()
    for key in ("PIERRE/existing", "pierre/unknown"):
        missing = ledger.client.patch(f"/api/v1/governance/transactions/{key}/customization", headers=ledger.headers, json=payload)
        assert missing.status_code == 404
    with ledger.sessions.begin() as db:
        db.add(user(OTHER))
    another = JWTService(SECRET, 60, 7).create_access_token(OTHER)
    assert ledger.client.patch(root + "/customization", headers={"Authorization": f"Bearer {another}"}, json=payload).status_code == 403


def test_fin02_b_homonyms_group_by_label_and_search_pages_with_one_account_query(ledger):
    with ledger.sessions.begin() as db:
        db.add_all([Category(provider=namespace, name="Alimentação") for namespace in ("pierre", "PIERRE")])
    ledger.state.payload["data"] = [
        {**raw(f"synthetic-{i:03}", "2.00"), "category": "Outros",
         "account_id": "account-a" if i % 2 == 0 else "account-b"}
        for i in range(100)
    ]
    assert import_request(ledger, IMPORTS[0]).status_code == 200
    for index, namespace in enumerate(("pierre", "PIERRE")):
        path = f"/api/v1/governance/transactions/pierre/synthetic-{index:03}"
        assert ledger.client.patch(path + "/classify", headers=ledger.headers,
                                   json={"economic_classification": "SAIDA"}).status_code == 200
        assert ledger.client.patch(path + "/customization", headers=ledger.headers, json={
            "expected_revision": 0, "custom_category": {"provider": namespace, "name": "Alimentação"},
            "custom_description": "Agrupamento sintético",
        }).status_code == 200
    query_path = "/api/v1/governance/transactions"
    assert ledger.client.get(query_path, headers=ledger.headers,
                             params={"effective_category": "Alimentação", "category": "Outros"}).status_code == 422
    groups = ledger.client.get("/api/v1/dashboard/categories", headers=ledger.headers, params={"month": "2026-01"})
    assert groups.json() == [
        {"category": "Alimentação", "category_provider": provider,
         "category_name": "Alimentação", "total": 2.0, "provisional": False}
        for provider in ("PIERRE", "pierre")
    ]

    account_lookups = []

    def collect(_connection, _cursor, statement, *_args):
        if "FROM accounts" in statement and "WHERE (accounts.provider, accounts.external_id) IN" in statement:
            account_lookups.append(statement)

    engine = ledger.sessions.kw["bind"]
    event.listen(engine, "before_cursor_execute", collect)
    try:
        response = ledger.client.get(query_path, headers=ledger.headers, params={"q": "agrupamento sintetico", "page_size": 100})
    finally:
        event.remove(engine, "before_cursor_execute", collect)
    assert response.status_code == 200
    assert response.json()["total"] == 2 and len(response.json()["items"]) == 2
    assert len(account_lookups) == 1

    compact = ledger.client.get(query_path, headers=ledger.headers,
                                params={"q": "agrupamento sintetico", "page_size": 100,
                                        "view": "operational"})
    assert compact.status_code == 200
    assert compact.json()["total"] == response.json()["total"]
    assert len(compact.content) < len(response.content)
    assert {(row["provider"], row["external_id"]) for row in compact.json()["items"]} == {
        (row["raw"]["provider"], row["raw"]["external_id"]) for row in response.json()["items"]
    }
    for row in compact.json()["items"]:
        assert row["description"] == "Agrupamento sintético"
        assert row["description_source"] == "USER_OVERRIDE"
        assert (row["category_provider"], row["category_name"]) in {
            ("pierre", "Alimentação"), ("PIERRE", "Alimentação")
        }
        assert row["original_amount"] == "2.00" and row["brl_amount"] == "2.00"
        assert row["money_status"] == "REPORTED"
        assert "raw" not in row and "customization" not in row and "history" not in row
    assert ledger.client.get(query_path, params={"view": "operational"}).status_code == 401
    unknown_view = ledger.client.get(query_path, headers=ledger.headers, params={"view": "unknown"})
    assert unknown_view.status_code == 422, unknown_view.status_code
    with ledger.sessions() as db:
        db.add(user(OTHER))
        db.commit()
    other_token = JWTService(SECRET, 60, 7).create_access_token(str(OTHER))
    assert ledger.client.get(query_path, headers={"Authorization": f"Bearer {other_token}"},
                             params={"view": "operational"}).status_code == 403


def activate_synthetic_account_currency(ledger, account="account-a", currency="BRL"):
    for review in ledger.review["account_confirmations"]:
        if review["external_id"] == account:
            review["monetary_authority"] = {
                "currency": currency,
                "source": "OWNER_REVIEWED_STATEMENT",
                "account_amount_semantics": "TRANSACTION_PRINCIPAL_EXCLUDING_SEPARATE_TAX",
                "evidence": "Synthetic statement verified principal and currency",
            }
    with ledger.sessions() as db:
        ledger.save_cert(issue_certificate(db, ledger.review, days=30, capabilities=set(ledger.cert.capabilities)))


@pytest.mark.parametrize(("extra_json", "amount", "expected"), [
    ('{"amount_in_account_currency":26.11}', "4.94", "26.11"),
    ('{"amount_in_account_currency":"-26.11"}', "-4.94", "-26.11"),
    ('{"amount_in_account_currency":0}', "0.00", "0.00"),
    ('{"amount_in_account_currency":"0.00"}', "4.94", "0.00"),
    ('{"amount_in_account_currency":true}', "4.94", None),
    ('{"amount_in_account_currency":"NaN"}', "4.94", None),
    ('{"amount_in_account_currency":Infinity}', "4.94", None),
    ('{"amount_in_account_currency":"26,11"}', "4.94", None),
    ('{"amount_in_account_currency":"26.119"}', "4.94", None),
    ('{"amount_in_account_currency":"-26.11"}', "4.94", None),
    ('{"amount_in_account_currency":null}', "4.94", None),
    ('{"amount_in_account_currency":"26.11"}', "0.00", None),
    ('{}', "4.94", None),
    ('{invalid', "4.94", None),
])
def test_fin01_account_amount_is_decimal_and_directionally_compatible(extra_json, amount, expected):
    authority = SimpleNamespace(currency="BRL")
    account = SimpleNamespace(provider="pierre", external_id="synthetic", monetary_authority=authority)
    tx = Transaction(account_provider="pierre", account_external_id="synthetic", currency="USD",
                     extra_json=extra_json, status="POSTED", amount=Decimal(amount))
    money = LedgerMoneyResolver([account]).resolve(tx)
    assert money.brl_amount == (None if expected is None else Decimal(expected))
    assert money.original_amount == Decimal(amount)
    authority.currency = "EUR"
    assert LedgerMoneyResolver([account]).resolve(tx).brl_amount is None
    authority.currency = "BRL"
    tx.account_provider = "PIERRE"
    assert LedgerMoneyResolver([account]).resolve(tx).brl_amount is None


def test_fin01_normalized_ledger_and_health(ledger, monkeypatch):
    activate_synthetic_account_currency(ledger)
    monkeypatch.setattr(financial_health, "SessionLocal", ledger.sessions)
    monkeypatch.setattr(financial_health, "_current_reference_month", lambda: "2026-05")
    ledger.state.payload = {"success": True, "data": [
        {**raw("native-brl", "20.50"), "category": "Local"},
        {**raw("purchase-a", "4.94"), "currency_code": "USD", "amount_in_account_currency": "26.11",
         "category": "International"},
        {**raw("tax-a", "0.91"), "category": "IOF"},
        {**raw("purchase-b", "20.03"), "currency_code": "USD", "amount_in_account_currency": Decimal("103.93"),
         "category": "International"},
        {**raw("tax-b", "3.64"), "category": "IOF"},
        {**raw("purchase-pending", "17.85"), "currency_code": "USD", "amount_in_account_currency": "103.90",
         "status": "PENDING", "category": "Pending purchase"},
    ]}
    assert import_request(ledger, IMPORTS[0]).status_code == 200
    with ledger.sessions.begin() as db:
        for key in ("purchase-a", "tax-a", "purchase-b", "tax-b"):
            TransactionRepository().classify(db, "pierre", key, "SAIDA")
        db.get(Transaction, ("pierre", "native-brl")).date = datetime(2025, 12, 10)
        for key, month, amount, currency, classification in (
            ("unknown-foreign", 2, "10.00", "USD", "SAIDA"),
            ("february-income", 2, "200.00", "BRL", "ENTRADA"),
            ("february-local-expense", 2, "5.00", "BRL", "SAIDA"),
            ("explicit-zero", 4, "0.00", "BRL", "SAIDA"),
        ):
            db.add(Transaction(
                provider="pierre", external_id=key, account_provider="pierre", account_external_id="account-b",
                description="Synthetic", category="International" if currency == "USD" else "Local",
                amount=Decimal(amount), currency=currency, date=datetime(2026, month, 10),
                status="POSTED", type="DEBIT", governance_status="CLASSIFIED",
                economic_classification=classification,
                extra_json='{"amount_in_account_currency":"55.00"}' if currency == "USD" else None,
            ))
        TransactionRepository().classify(db, "pierre", "native-brl", "SAIDA")

    def get(path, **params):
        response = ledger.client.get(f"/api/v1/{path}", headers=ledger.headers, params=params)
        assert response.status_code == 200, response.text
        return response.json()

    rows = {row["external_id"]: row for row in get("transactions")}
    assert rows["native-brl"]["monetary"]["source"] == "ORIGINAL_BRL"
    assert rows["native-brl"]["monetary"]["brl_amount"] == "20.50"
    assert rows["purchase-a"]["monetary"] == {
        "original_amount": "4.94", "original_currency": "USD", "brl_amount": "26.11",
        "normalized_currency": "BRL", "source": "PIERRE_ACCOUNT_AMOUNT", "status": "REPORTED", "reason": None,
    }
    assert rows["purchase-b"]["monetary"]["brl_amount"] == "103.93"
    assert rows["purchase-pending"]["monetary"]["status"] == "PROVISIONAL"
    assert rows["purchase-pending"]["monetary"]["brl_amount"] == "103.90"
    assert rows["unknown-foreign"]["monetary"]["reason"] == "ACCOUNT_CURRENCY_NOT_AUTHORIZED"
    assert Decimal(rows["purchase-a"]["monetary"]["brl_amount"]) + Decimal(rows["tax-a"]["amount"]) == Decimal("27.02")
    assert Decimal(rows["purchase-b"]["monetary"]["brl_amount"]) + Decimal(rows["tax-b"]["amount"]) == Decimal("107.57")
    assert get("dashboard/summary-v2", month="2026-01")["despesas"]["current"] == 134.59
    assert get("dashboard/pacing-v2", month="2026-01")["current_expenses"] == 134.59
    for endpoint, field in (("heatmap", "amount"), ("categories", "total")):
        assert sum(Decimal(str(row[field])) for row in get(f"dashboard/{endpoint}", month="2026-01")) == Decimal("134.59")
    assert get("governance/summary", start_date="2026-01-01", end_date="2026-01-31",
               account_external_id="account-a", account_provider="pierre")["total_saida"] == 134.59

    health = "financial-health/"
    assert get(health + "cashflow", reference_month="2026-01")["total_expense"] == "134.59"
    february = get(health + "cashflow", reference_month="2026-02")
    assert february["total_income"] == "200.00" and february["total_expense"] is None
    assert february["net_cashflow"] is None and february["savings_rate"] is None
    april = get(health + "cashflow", reference_month="2026-04")
    assert april["total_expense"] == "0.00" and april["has_contributions"]
    assert april["average_monthly_income"] == "100.00"
    assert april["baseline_unavailable"] and april["average_monthly_expense"] is None
    assert not get(health + "cashflow", reference_month="2026-03")["has_contributions"]
    history = get(health + "history", reference_month="2026-04")
    assert [row["reference_month"] for row in history] == ["2025-12", "2026-01", "2026-02", "2026-04"]
    assert history[2]["total_expense"] is None
    categories = get(health + "categories", reference_month="2026-02")
    assert categories["total_expense"] is None and categories["top_category"] is None
    assert [(item["category"], item["expense_total"], item["share_of_expenses"]) for item in categories["categories"]] == [
        ("Local", "5.00", None), ("International", None, None),
    ]
    trends = get(health + "trends", reference_month="2026-02")
    assert trends["unavailable_categories"] == ["International"]
    assert [metric["direction"] for metric in trends["global"]["metrics"]][:2] == ["INCREASED", "INSUFFICIENT_DATA"]
    assert get(health + "anomalies", reference_month="2026-02")["unavailable_categories"] == ["International"]

    purchase_path = "governance/transactions/pierre/purchase-pending"
    classification = ledger.client.patch(f"/api/v1/{purchase_path}/classify", headers=ledger.headers,
                                         json={"economic_classification": "SAIDA"})
    assert classification.status_code == 200, classification.text
    history = get(purchase_path)["history"]
    pending = get(health + "cashflow", reference_month="2026-01")
    assert pending["provisional"] and pending["total_expense"] == "238.49"
    assert get(health + "history", reference_month="2026-01")[-1]["provisional"]
    assert get("dashboard/summary-v2", month="2026-01")["despesas"]["provisional"]

    # A status update without a fresh amount cannot promote the old quote.
    ledger.state.payload = {"success": True, "data": [
        {**raw("purchase-pending", "17.85"), "currency_code": "USD",
         "status": "POSTED", "category": "Pending purchase"},
    ]}
    assert import_request(ledger, IMPORTS[0]).status_code == 200
    assert get(health + "cashflow", reference_month="2026-01")["total_expense"] is None
    with ledger.sessions() as db:
        tx = db.get(Transaction, ("pierre", "purchase-pending"))
        assert json.loads(tx.extra_json)["amount_in_account_currency"] == "103.90"

    ledger.state.payload = {"success": True, "data": [
        {**raw("purchase-pending", "17.85"), "currency_code": "USD", "amount_in_account_currency": "103.91",
         "status": "POSTED", "category": "Pending purchase"},
    ]}
    assert import_request(ledger, IMPORTS[0]).status_code == 200
    updated = get(purchase_path)
    assert updated["raw"]["status"] == "POSTED"
    assert updated["raw"]["monetary"] == {
        "original_amount": "17.85", "original_currency": "USD", "brl_amount": "103.91",
        "normalized_currency": "BRL", "source": "PIERRE_ACCOUNT_AMOUNT", "status": "REPORTED", "reason": None,
    }
    assert updated["governance"] == classification.json()["governance"]
    assert updated["history"] == history
    assert get(health + "cashflow", reference_month="2026-01")["total_expense"] == "238.50"

    foreign_session = JWTService(SECRET, 60, 7).create_access_token(OTHER)
    response = ledger.client.get("/api/v1/transactions", headers={"Authorization": f"Bearer {foreign_session}"})
    assert response.status_code in (401, 403)


@pytest.mark.parametrize(("currency", "other_amount", "expected_expenses"), [
    ("BRL", "10.25", 30.75),
    ("USD", "10.25", None),
    ("EUR", "10.25", None),
    ("XXX", "10.25", None),
    ("", "10.25", None),
])
def test_fin01_native_currency_and_brl_dashboard_aggregates(ledger, currency, other_amount, expected_expenses):
    source_rows = [
        {**raw("native", other_amount), "currency_code": currency or "USD",
         "date": "2026-01-31T23:59:59.999000", "account_id": "account-b", "category": "Other"},
        {**raw("brl", "20.50"), "category": "Domestic"},
        raw("income", "30.75"),
        {**raw("ignored", "100"), "currency_code": "USD"},
        {**raw("pending", "100"), "currency_code": "USD"},
    ]
    ledger.state.payload = {"success": True, "data": source_rows}
    assert import_request(ledger, "/api/v1/pierre/import").status_code == 200
    with ledger.sessions.begin() as db:
        repo = TransactionRepository()
        native = db.get(Transaction, ("pierre", "native"))
        assert (native.amount, native.currency) == (Decimal("10.25"), currency or "USD")
        if currency == "":
            native.currency = ""  # Simulate a legacy unknown, outside current importer validation.
        for key, classification in (("native", "SAIDA"), ("brl", "SAIDA"), ("income", "ENTRADA"), ("ignored", "IGNORAR")):
            repo.classify(db, "pierre", key, classification)
    before = ledger.snapshot()

    def get(path, **params):
        return ledger.client.get(f"/api/v1/{path}", headers=ledger.headers, params=params)

    raw_rows = {item["external_id"]: item for item in get("transactions").json()}
    assert raw_rows["native"]["amount"] == "10.25"
    assert raw_rows["native"]["currency"] == currency
    raw_governance = get("governance/transactions/pierre/native").json()["raw"]
    assert raw_governance["currency"] == (currency or None)
    operational = get("governance/transactions", view="operational").json()
    native_row = next(row for row in operational["items"] if row["external_id"] == "native")
    assert native_row["original_amount"] == "10.25"
    assert native_row["original_currency"] == (currency or None)
    assert native_row["brl_amount"] == ("10.25" if currency == "BRL" else None)
    assert native_row["money_status"] == ("REPORTED" if currency == "BRL" else "UNAVAILABLE")

    kpis = get("dashboard/summary-v2", month="2026-01").json()
    assert kpis["receitas"]["current"] == 30.75
    assert kpis["despesas"]["current"] == expected_expenses
    assert kpis["saldo_liquido"]["current"] == (0 if currency == "BRL" else None)
    assert kpis["patrimonio"] == {"current": None, "previous": None, "delta_pct": None, "provisional": False}
    assert kpis["despesas"]["delta_pct"] is None  # zero comparison base has no percentage
    assert kpis["currency_status"] == ("BRL" if currency == "BRL" else "INCOMPATIBLE_CURRENCY")

    pacing = get("dashboard/pacing-v2", month="2026-01").json()
    assert pacing["current_expenses"] == expected_expenses
    assert pacing["previous_expenses"] == 0
    assert pacing["daily_data"][30]["current_amount"] == (10.25 if currency == "BRL" else None)
    assert pacing["daily_data"][30]["previous_amount"] == 0

    for route in ("heatmap", "categories"):
        response = get(f"dashboard/{route}", month="2026-01")
        if currency == "BRL":
            assert response.status_code == 200, response.text
            amounts = [Decimal(str(item["amount"] if route == "heatmap" else item["total"]))
                       for item in response.json()]
            assert sum(amounts) == Decimal("30.75")
        else:
            assert response.status_code == 422
            assert response.json() == {"detail": {"code": "INCOMPATIBLE_CURRENCY"}}

    # All-account gross endpoint includes ignored and pending rows per its original contract.
    assert get("dashboard").json()["total_amount"] is None
    month = {"start_date": "2026-01-01", "end_date": "2026-01-31"}
    mixed = get("governance/summary", **month).json()
    assert mixed["total_saida"] == expected_expenses
    assert mixed["total_entrada"] == 30.75
    assert mixed["resultado"] == (0 if currency == "BRL" else None)
    assert mixed["ignored_count"] == 2 and mixed["pending_count"] == 1
    for filters in (
        {"category": "Domestic"},
        {"account_external_id": "account-a", "account_provider": "pierre"},
        {"end_date": "2026-01-12"},
    ):
        assert get("governance/summary", **{**month, **filters}).json()["total_saida"] == 20.50
    native_only = get("governance/summary", **month, category="Other").json()
    assert native_only["total_saida"] == (10.25 if currency == "BRL" else None)
    assert get("governance/summary", **month, economic_classification="ENTRADA").json()["resultado"] == 30.75
    empty = get("governance/summary", start_date="2026-02-01", end_date="2026-02-28").json()
    assert empty["resultado"] == 0 and empty["classified_count"] == 0
    assert get("dashboard/summary-v2", month="2026-02").json()["despesas"]["current"] is None
    assert ledger.snapshot() == before


@pytest.mark.parametrize("endpoint", IMPORTS)
def test_fin02_syncs_account_metadata_independently_of_transaction(ledger, endpoint):
    raw_transaction = raw("existing", "12.34")
    fields = ("subtype", "bank", "connector", "credit_metadata_json")
    ledger.state.payload["data"] = [{
        **raw_transaction, "account_subtype": "CHECKING", "item_bank_name": "Bank A",
        "connector_name": "Connector A", "account_credit_data": {"limit": "80.00", "currency": "BRL"},
    }]
    last_sync = datetime(2026, 1, 10)
    with ledger.sessions.begin() as db:
        db.get(Account, ("pierre", "account-a")).last_sync = last_sync
        db.get(Account, ("pierre", "account-b")).bank = "Other account"

    def current_metadata():
        with ledger.sessions() as db:
            account = db.get(Account, ("pierre", "account-a"))
            assert account.last_sync == last_sync
            assert db.get(Account, ("pierre", "account-b")).bank == "Other account"
            return tuple(getattr(account, field) for field in fields)

    assert import_request(ledger, endpoint).status_code == 200
    original = current_metadata()
    assert original[:3] == ("CHECKING", "Bank A", "Connector A")
    assert json.loads(original[3]) == {"limit": "80.00", "currency": "BRL"}

    # Change only the account, replacing the structured value as a whole.
    ledger.state.payload["data"] = [{
        **raw_transaction, "account_subtype": "SAVINGS", "item_bank_name": "Bank B",
        "connector_name": "Connector B", "account_credit_data": {"limit": "90.00"},
    }]
    result = import_request(ledger, endpoint)
    assert result.status_code == 200, result.text
    assert result.json()["skipped"] == 1
    updated = current_metadata()
    assert updated[:3] == ("SAVINGS", "Bank B", "Connector B")
    assert json.loads(updated[3]) == {"limit": "90.00"}
    with ledger.sessions() as db:
        run = db.scalars(select(SyncLogModel).order_by(SyncLogModel.start_time.desc())).first()
        assert run.accounts_synced == 1 and run.updated == 0 and run.ignored == 1
        assert [effect["action"] for effect in run.provider_metadata["effects"]] == ["SKIP"]

    # Repeating the request preserves the success log without account or ledger-row writes.
    writes = []

    def track_writes(_connection, _cursor, statement, *_args):
        if statement.upper().startswith(("INSERT INTO ACCOUNTS", "UPDATE ACCOUNTS",
                                         "INSERT INTO TRANSACTIONS", "UPDATE TRANSACTIONS")):
            writes.append(statement)

    engine = ledger.sessions.kw["bind"]
    event.listen(engine, "before_cursor_execute", track_writes)
    try:
        repeated = import_request(ledger, endpoint)
        assert repeated.status_code == 200 and repeated.json()["skipped"] == 1
        assert writes == []
    finally:
        event.remove(engine, "before_cursor_execute", track_writes)

    ledger.state.payload["data"] = [{**raw_transaction, "amount": Decimal("13.00")}]
    assert import_request(ledger, endpoint).status_code == 200
    assert current_metadata() == updated

    ledger.state.payload["data"] = [{
        **raw_transaction, "amount": Decimal("14.00"), "account_subtype": "CARD",
    }]
    assert import_request(ledger, endpoint).status_code == 200
    assert current_metadata() == ("CARD", *updated[1:])

    ledger.state.payload["data"] = [{
        **raw_transaction, "amount": Decimal("15.00"), "account_name": None, "account_type": None,
        "account_subtype": None, "item_bank_name": None, "connector_name": None, "account_credit_data": None,
    }]
    assert import_request(ledger, endpoint).status_code == 200
    assert current_metadata() == (None, None, None, None)
    with ledger.sessions() as db:
        account = db.get(Account, ("pierre", "account-a"))
        assert (account.name, account.type) == ("Reviewed A", "BANK")
        tx = db.get(Transaction, ("pierre", "existing"))
        assert tx.amount == Decimal("15.00") and db.query(Transaction).count() == 1
        assert (tx.governance_status, tx.economic_classification, tx.notes, tx.investment_name) == (
            "CLASSIFIED", "IGNORAR", "Keep governance", "Synthetic"
        )
        assert db.query(GovernanceAuditLog).count() == 1


@pytest.mark.parametrize("endpoint", IMPORTS)
def test_fin02_rejects_invalid_account_metadata_without_writes(ledger, endpoint):
    ledger.state.payload["data"][0]["item_bank_name"] = "Valid earlier update"
    ledger.state.payload["data"][1]["connector_name"] = {"invalid": "not a string"}
    before = ledger.snapshot()
    assert import_request(ledger, endpoint).status_code == 422
    assert ledger.snapshot() == before


@pytest.mark.parametrize("endpoint", IMPORTS)
def test_fin02_account_update_failure_rolls_back_account_transaction_and_log(ledger, monkeypatch, endpoint):
    assert import_request(ledger, endpoint).status_code == 200
    ledger.state.payload["data"][0]["item_bank_name"] = "Account-only change"
    ledger.state.payload["data"][1]["amount"] = Decimal("1.50")
    before = ledger.snapshot()
    upsert = AccountRepository.upsert
    attempted = []

    def fail_after_upsert(self, db, data):
        account = upsert(self, db, data)
        attempted.append(account.bank)
        assert db.get(Transaction, ("pierre", "new")).amount == Decimal("1.50")
        raise RuntimeError("Synthetic failure after account write")

    monkeypatch.setattr(AccountRepository, "upsert", fail_after_upsert)
    assert import_request(ledger, endpoint).status_code == 502
    assert attempted == ["Account-only change"]
    assert ledger.snapshot() == before


@pytest.mark.parametrize("endpoint", IMPORTS)
def test_both_importers_atomic_idempotent_preserve_raw_governance_and_decimal(ledger, endpoint):
    response = import_request(ledger, endpoint)
    assert response.status_code == 200, response.text
    assert response.json().get("success", response.json().get("status") == "success")
    with ledger.sessions() as db:
        old = db.get(Transaction, ("pierre", "existing"))
        assert old.amount == Decimal("12.34")
        assert old.original_description == "Keep original"
        assert (old.governance_status, old.economic_classification, old.notes) == ("CLASSIFIED", "IGNORAR", "Keep governance")
        assert db.get(Transaction, ("pierre", "new")).amount == Decimal("0.10")
        assert db.query(GovernanceAuditLog).count() == 1
        assert db.query(GovernanceAuditLog).one().changed_by is None
    repeated = import_request(ledger, endpoint)
    assert repeated.status_code == 200, repeated.text
    assert repeated.json()["skipped"] == 2
    with ledger.sessions() as db:
        assert db.query(Transaction).count() == 2
        runs = db.query(SyncLogModel).all()
        assert len(runs) == 2 and all(r.status == SyncStatus.SUCCESS for r in runs)
        assert all(r.provider_metadata["certificate_id"] == str(ledger.cert.certificate_id) for r in runs)


@pytest.mark.parametrize("case", ["missing", "revoked", "expired", "signature", "database", "installation", "connection", "capability", "second-user", "unknown-account", "disabled", "production"])
@pytest.mark.parametrize("endpoint", IMPORTS)
def test_denials_have_no_writes_or_provider_construction(ledger, monkeypatch, case, endpoint):
    if case == "missing":
        ledger.cert_path.unlink()
    elif case == "signature":
        value = json.loads(ledger.cert_path.read_text())
        value["payload"]["accounts"][0]["external_id"] = "forged"
        ledger.cert_path.write_text(json.dumps(value))
    elif case == "second-user":
        with ledger.sessions() as db:
            db.add(user(OTHER)); db.commit()
    elif case == "unknown-account":
        with ledger.sessions() as db:
            db.add(Account(provider="pierre", external_id="unreviewed", name="Unreviewed", type="BANK")); db.commit()
    elif case in {"disabled", "production", "connection"}:
        monkeypatch.setattr(settings, {"disabled": "LOCAL_LEDGER_ENABLED", "production": "ENVIRONMENT", "connection": "PIERRE_API_KEY"}[case],
                            {"disabled": False, "production": "production", "connection": "another-synthetic-connection"}[case])
    else:
        changes = {"revoked": {"revoked": True}, "expired": {"expires_at": datetime.now(timezone.utc) - timedelta(days=1)},
                   "database": {"database_identity": "different"}, "installation": {"installation_id": uuid4()},
                   "capability": {"capabilities": frozenset({"read"})}}[case]
        ledger.save_cert(ledger.cert.model_copy(update=changes))
    before = ledger.snapshot()
    assert import_request(ledger, endpoint).status_code == 403
    assert ledger.snapshot() == before
    assert ledger.state.calls == []


@pytest.mark.parametrize("endpoint", IMPORTS)
@pytest.mark.parametrize("failure", ["unknown-source-account", "partial", "provider-exception", "persist", "revoked-during-fetch", "duplicate-conflict", "float"])
def test_import_failures_roll_back_every_financial_effect(ledger, monkeypatch, endpoint, failure):
    if failure == "unknown-source-account":
        ledger.state.payload["data"][1]["account_id"] = "outside"
    elif failure == "partial":
        ledger.state.payload["partial"] = True
    elif failure == "provider-exception":
        ledger.state.failure = RuntimeError("Synthetic partial fetch")
    elif failure == "persist":
        original = TransactionRepository.upsert
        def broken(self, db, data):
            if data["external_id"] == "new":
                raise RuntimeError("Synthetic persistence failure after first row")
            return original(self, db, data)
        monkeypatch.setattr(TransactionRepository, "upsert", broken)
    elif failure == "revoked-during-fetch":
        ledger.state.hook = lambda: ledger.save_cert(ledger.cert.model_copy(update={"revoked": True}))
    elif failure == "duplicate-conflict":
        ledger.state.payload["data"].append(raw("new", "0.20"))
    elif failure == "float":
        ledger.state.payload["data"][1]["amount"] = 0.1
    before = ledger.snapshot()
    response = import_request(ledger, endpoint)
    assert response.status_code in {403, 422, 502}, response.text
    assert ledger.snapshot() == before


READS = (
    "/api/v1/accounts", "/api/v1/transactions", "/api/v1/categories", "/api/v1/dashboard",
    "/api/v1/dashboard/summary-v2?month=2026-01", "/api/v1/dashboard/pacing-v2?month=2026-01",
    "/api/v1/dashboard/heatmap?month=2026-01", "/api/v1/dashboard/categories?month=2026-01",
    "/api/v1/governance/transactions", "/api/v1/governance/transactions/pierre/existing",
    "/api/v1/governance/transactions/pierre/existing/history", "/api/v1/governance/summary",
    "/api/v1/governance/audit-log", "/api/v1/dashboard/import-status",
)


@pytest.mark.parametrize("path", READS)
def test_adjacent_reads_require_real_certificate(ledger, path):
    before = ledger.snapshot()
    assert ledger.client.get(path, headers=ledger.headers).status_code == 200
    ledger.cert_path.unlink()
    assert ledger.client.get(path, headers=ledger.headers).status_code == 403
    assert ledger.snapshot() == before


def test_governance_and_history_are_scoped_and_actor_is_recorded(ledger):
    path = "/api/v1/governance/transactions/pierre/existing"
    before = ledger.snapshot()
    ledger.save_cert(ledger.cert.model_copy(update={"capabilities": frozenset({"read"})}))
    assert ledger.client.patch(path + "/classify", json={"economic_classification": "SAIDA"}, headers=ledger.headers).status_code == 403
    assert ledger.snapshot() == before
    ledger.save_cert()
    response = ledger.client.patch(path + "/classify", json={"economic_classification": "SAIDA"}, headers=ledger.headers)
    assert response.status_code == 200, response.text
    with ledger.sessions() as db:
        last = db.query(GovernanceAuditLog).order_by(GovernanceAuditLog.id.desc()).first()
        audit_id = last.id
        assert last.changed_by == str(OWNER)
    response = ledger.client.post(path + f"/rollback/{audit_id}", headers=ledger.headers)
    assert response.status_code == 200, response.text
    detail = ledger.client.get(path, headers=ledger.headers)
    assert detail.status_code == 200 and detail.json()["history_available"] is True
    audit_page = ledger.client.get("/api/v1/governance/audit-log",
                                   params={"limit": 1, "offset": 1, "external_id": "existing"},
                                   headers=ledger.headers)
    assert audit_page.status_code == 200 and len(audit_page.json()) == 1
    assert audit_page.json()[0]["transaction_description"] is not None
    assert ledger.client.get("/api/v1/governance/transactions/other/outside", headers=ledger.headers).status_code == 404
    with ledger.sessions() as db:
        assert db.get(Transaction, ("pierre", "existing")).economic_classification == "IGNORAR"
        assert db.query(GovernanceAuditLog).count() == 3


def test_pierre_run_history_has_no_bypass_and_no_fake_rollback(ledger):
    assert import_request(ledger, IMPORTS[0]).status_code == 200
    with ledger.sessions() as db:
        run_id = db.query(SyncLogModel).one().id
    paths = ["/api/v1/governance/dashboard", "/api/v1/governance/imports",
             "/api/v1/governance/reconciliation/diagnostics",
             f"/api/v1/governance/imports/{run_id}", f"/api/v1/governance/imports/{run_id}/staging-items"]
    for path in paths:
        assert ledger.client.get(path, headers=ledger.headers).status_code == 200
    ledger.save_cert(ledger.cert.model_copy(update={"capabilities": frozenset({"read"})}))
    assert ledger.client.get("/api/v1/governance/reconciliation/diagnostics",
                             headers=ledger.headers).status_code == 403
    ledger.save_cert()
    assert ledger.client.post(f"/api/v1/governance/imports/{run_id}/rollback", headers=ledger.headers).status_code == 409
    ledger.cert_path.unlink()
    before = ledger.snapshot()
    for path in paths:
        assert ledger.client.get(path, headers=ledger.headers).status_code == 403
    assert ledger.snapshot() == before


def test_offline_review_requires_evidence_and_does_not_change_database(ledger, tmp_path, monkeypatch):
    before = ledger.snapshot()
    monkeypatch.setattr(settings, "DATABASE_URL", f"sqlite+aiosqlite:///{ledger.path.as_posix()}")
    review_path = tmp_path / "review.json"
    assert certify_main(["prepare", "--review", str(review_path)]) == 0
    ledger.cert_path.unlink()
    assert certify_main(["certify", "--review", str(review_path), "--capability", "read", "--confirm-reviewed-accounts", "--confirm-reviewed-connection"]) == 1
    review_path.write_text(json.dumps(ledger.review), encoding="utf-8")
    assert certify_main(["certify", "--review", str(review_path), "--capability", "read", "--confirm-reviewed-accounts", "--confirm-reviewed-connection"]) == 0
    assert ledger.client.get("/api/v1/accounts", headers=ledger.headers).status_code == 200
    assert certify_main(["revoke"]) == 0
    assert ledger.client.get("/api/v1/accounts", headers=ledger.headers).status_code == 403
    assert ledger.snapshot() == before


def test_proxy_stays_closed_without_provider_scope_contract(ledger):
    response = ledger.client.get("/api/v1/pierre/installments", headers=ledger.headers)
    assert response.status_code == 403
    assert response.json() == {"detail": {"code": "INSTALLMENTS_SCOPE_UNCERTIFIED"}}
    ledger.save_cert(ledger.cert.model_copy(update={"capabilities": frozenset({"history"})}))
    refused = ledger.client.get("/api/v1/pierre/installments", headers=ledger.headers)
    assert refused.status_code == 403 and refused.json() != response.json()
    assert ledger.client.get("/api/v1/pierre/installments").status_code == 401
    assert ledger.state.calls == []


@pytest.mark.parametrize("ledger", ["legacy_audit"], indirect=True)
def test_observed_installments_expose_only_certified_transaction_facts(ledger):
    with ledger.sessions() as db:
        db.add_all([
            Transaction(provider="pierre", external_id="part-2", account_provider="pierre",
                        account_external_id="account-a", description="Synthetic purchase",
                        category="Existing category", amount=Decimal("31.25"),
                        currency="BRL", date=datetime(2026, 2, 12),
                        status="POSTED", type="DEBIT", installment_number=2,
                        total_installments=4, manual_transaction=False),
            Transaction(provider="pierre", external_id="part-missing", account_provider="pierre",
                        account_external_id="account-b", description="Incomplete metadata",
                        amount=Decimal("12.34"), currency="USD", date=datetime(2026, 3, 12),
                        status="PENDING", type="DEBIT", installment_number=1,
                        manual_transaction=False),
        ])
        db.commit()
    response = ledger.client.get("/api/v1/pierre/installments/observed", headers=ledger.headers)
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["source"] == "GOVERNED_PIERRE_TRANSACTIONS"
    assert body["coverage"] == "OBSERVED_ONLY"
    assert body["state"] == "OBSERVED"
    assert body["purchase_grouping_available"] is False
    assert body["purchase_grouping_reason"] == "ORIGINAL_PURCHASE_ID_NOT_PRESERVED"
    assert body["future_obligations_available"] is False
    assert body["total"] == 2
    assert body["items"][0]["metadata_status"] == "INCOMPLETE"
    assert body["items"][0]["brl_amount"] is None
    assert body["items"][0]["money_status"] == "UNAVAILABLE"
    assert body["items"][1]["original_amount"] == "31.25"
    assert body["items"][1]["account_name"] == "Reviewed A"
    assert (body["items"][1]["category_provider"], body["items"][1]["category_name"],
            body["items"][1]["category_display_name"]) == (
                "pierre", "Existing category", "Existing category")
    assert body["items"][1]["installment_number"] == 2
    assert body["items"][1]["total_installments"] == 4
    assert not any("remaining" in row or "purchase_id" in row or "due_date" in row
                   for row in body["items"])
    assert ledger.state.calls == []

    filtered = ledger.client.get("/api/v1/pierre/installments/observed", headers=ledger.headers,
                                 params={"account_provider": "pierre", "account_external_id": "account-a",
                                         "start_date": "2026-02-01", "end_date": "2026-02-28",
                                         "page_size": 1})
    assert filtered.status_code == 200 and filtered.json()["total"] == 1
    assert filtered.json()["items"][0]["account_external_id"] == "account-a"
    assert ledger.client.get("/api/v1/pierre/installments/observed", headers=ledger.headers,
                             params={"account_external_id": "account-a"}).status_code == 422
    assert ledger.client.get("/api/v1/pierre/installments/observed", headers=ledger.headers,
                             params={"account_provider": "pierre", "account_external_id": "unknown"}).status_code == 403
    assert ledger.client.get("/api/v1/pierre/installments/observed", headers=ledger.headers,
                             params={"start_date": "2026-04-01", "end_date": "2026-03-01"}).status_code == 422
    empty = ledger.client.get("/api/v1/pierre/installments/observed", headers=ledger.headers,
                              params={"start_date": "2020-01-01", "end_date": "2020-12-31"})
    assert empty.json()["state"] == "NO_OBSERVATIONS" and empty.json()["total"] == 0
    assert ledger.client.get("/api/v1/pierre/installments/observed").status_code == 401
    assert ledger.client.get("/api/v1/pierre/installments", headers=ledger.headers).status_code == 403
    with ledger.sessions() as db:
        db.add(user(OTHER))
        db.commit()
    other_token = JWTService(SECRET, 60, 7).create_access_token(str(OTHER))
    assert ledger.client.get("/api/v1/pierre/installments/observed", headers={
        "Authorization": f"Bearer {other_token}"}).status_code == 403


@pytest.mark.parametrize("ledger", ["legacy_audit"], indirect=True)
def test_observed_installment_filters_and_coverage_use_full_filtered_set(ledger):
    with ledger.sessions() as db:
        db.add_all([
            Transaction(provider="pierre", external_id="complete", account_provider="pierre",
                        account_external_id="account-a", description="Synthetic 100%_literal",
                        amount=Decimal("10.00"), currency="BRL", date=datetime(2026, 2, 1),
                        status="POSTED", type="DEBIT", installment_number=1,
                        total_installments=3, manual_transaction=False),
            Transaction(provider="pierre", external_id="incomplete", account_provider="pierre",
                        account_external_id="account-b", description="Synthetic other",
                        amount=Decimal("20.00"), currency="USD", date=datetime(2026, 2, 2),
                        status="POSTED", type="DEBIT", installment_number=2,
                        manual_transaction=False),
            Transaction(provider="pierre", external_id="inconsistent", account_provider="pierre",
                        account_external_id="account-a", description="Synthetic other",
                        amount=Decimal("30.00"), currency="BRL", date=datetime(2026, 2, 3),
                        status="POSTED", type="DEBIT", installment_number=0,
                        total_installments=3, manual_transaction=False),
        ])
        db.commit()
    base = "/api/v1/pierre/installments/observed"
    response = ledger.client.get(base, headers=ledger.headers, params={"page_size": 1})
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["total"] == 3 and len(body["items"]) == 1
    assert body["items"][0]["external_id"] == "inconsistent"
    summary = body["filtered_summary"]
    assert summary["complete_metadata_count"] == 1
    assert summary["insufficient_brl_evidence_count"] == 1
    assert summary["metadata_coverage"] == {"numerator": 1, "denominator": 3, "percent": "33.33"}
    assert summary["brl_evidence_coverage"] == {"numerator": 2, "denominator": 3, "percent": "66.67"}
    assert summary["filters_applied"] == []
    second = ledger.client.get(base, headers=ledger.headers, params={"page": 2, "page_size": 1}).json()
    assert second["total"] == 3 and second["items"][0]["external_id"] == "incomplete"
    assert second["filtered_summary"] == summary
    for empty in ("", "   "):
        assert ledger.client.get(base, headers=ledger.headers, params={"q": empty}).json()["total"] == 3
    literal = ledger.client.get(base, headers=ledger.headers, params={"q": "%_literal"}).json()
    assert literal["total"] == 1 and literal["items"][0]["external_id"] == "complete"
    assert literal["filtered_summary"]["filters_applied"] == ["q"]
    for status in ("COMPLETE", "INCOMPLETE", "INCONSISTENT"):
        filtered = ledger.client.get(base, headers=ledger.headers,
                                     params={"metadata_status": status}).json()
        assert filtered["total"] == 1
        assert filtered["items"][0]["metadata_status"] == status
        assert filtered["filtered_summary"]["complete_metadata_count"] == (status == "COMPLETE")
    empty = ledger.client.get(base, headers=ledger.headers, params={"q": "not found"}).json()
    assert empty["state"] == "NO_OBSERVATIONS" and empty["total"] == 0
    assert empty["filtered_summary"]["metadata_coverage"]["percent"] is None
    assert ledger.client.get(base, headers=ledger.headers,
                             params={"q": "x" * 121}).status_code == 422
    assert ledger.client.get(base, headers=ledger.headers,
                             params={"metadata_status": "UNKNOWN"}).status_code == 422


def test_second_authenticated_user_cannot_use_certificate_or_import_history(ledger):
    with ledger.sessions() as db:
        db.add(user(OTHER)); db.commit()
    other_token = JWTService(SECRET, 60, 7).create_access_token(str(OTHER))
    before = ledger.snapshot()
    assert ledger.client.get("/api/v1/accounts", headers={"Authorization": f"Bearer {other_token}"}).status_code == 403
    assert ledger.snapshot() == before and ledger.state.calls == []


def test_run_identifier_is_not_authorization_and_other_domains_are_not_certified_by_pierre(ledger, monkeypatch):
    from backend.domain.enums.provider_type import ProviderType
    with ledger.sessions() as db:
        db.add(SyncLogModel(id="other-run", user_id=str(OTHER), provider=ProviderType.PIERRE,
                            status=SyncStatus.SUCCESS, provider_metadata={"staging_rows": [{"private": "synthetic"}]}))
        db.add(SyncLogModel(id="own-myprofit-run", user_id=str(OWNER), provider=ProviderType.MYPROFIT,
                            status=SyncStatus.RUNNING))
        db.commit()
    ledger.cert_path.unlink()
    for suffix in ("", "/staging-items"):
        assert ledger.client.get("/api/v1/governance/imports/other-run" + suffix, headers=ledger.headers).status_code == 404
    assert ledger.client.post("/api/v1/governance/imports/other-run/rollback", headers=ledger.headers).status_code == 404
    # Legacy mode permits reading an owned MyProfit run without Pierre authority.
    monkeypatch.setattr(settings, "WEALTH_SCOPE_ENABLED", False)
    assert ledger.client.get("/api/v1/governance/imports/own-myprofit-run", headers=ledger.headers).status_code == 200
    # Enabled Wealth requires its own certificate; the Pierre certificate is insufficient.
    monkeypatch.setattr(settings, "WEALTH_SCOPE_ENABLED", True)
    assert ledger.client.get("/api/v1/governance/imports/own-myprofit-run", headers=ledger.headers).status_code == 403


def test_partial_payload_and_orphaned_ledger_never_get_silently_certified(ledger):
    before = ledger.snapshot()
    ledger.state.payload["total"] = 99
    assert import_request(ledger, IMPORTS[0]).status_code == 422
    assert ledger.snapshot() == before
    with ledger.sessions() as db:
        db.add(GovernanceAuditLog(provider="pierre", external_id="orphan", action="ROLLBACK"))
        db.commit()
    assert ledger.client.get("/api/v1/accounts", headers=ledger.headers).status_code == 403


def test_scope_reassignment_is_allowed_only_between_reviewed_accounts(ledger):
    ledger.state.payload["data"][0]["account_id"] = "account-b"
    assert import_request(ledger, IMPORTS[0]).status_code == 200
    with ledger.sessions() as db:
        old = db.get(Transaction, ("pierre", "existing"))
        assert old.account_external_id == "account-b" and old.economic_classification == "IGNORAR"
    before = ledger.snapshot()
    ledger.state.payload["data"][0]["account_id"] = "not-reviewed"
    assert import_request(ledger, IMPORTS[0]).status_code == 403
    assert ledger.snapshot() == before


def test_missing_auth_and_inactive_policy_are_preserved(ledger):
    assert ledger.client.get("/api/v1/accounts").status_code == 401
    with ledger.sessions() as db:
        db.get(UserModel, OWNER).is_active = False
        db.commit()
    assert ledger.client.get("/api/v1/accounts", headers=ledger.headers).status_code == 400


def test_uppercase_legacy_adapter_namespace_is_preserved_without_duplicate_transactions(ledger):
    with ledger.sessions() as db:
        old_accounts = db.query(Account).all()
        for account in old_accounts:
            db.add(Account(provider="PIERRE", external_id=account.external_id, name=account.name, type=account.type))
        db.flush()
        old = db.get(Transaction, ("pierre", "existing"))
        old.provider = "PIERRE"
        old.account_provider = "PIERRE"
        db.query(GovernanceAuditLog).update({"provider": "PIERRE"})
        db.flush()
        for account in old_accounts:
            db.delete(account)
        db.commit()
        review = reviewed_inventory(db)
        review["connection_evidence"] = "Explicit synthetic connection review"
        review["account_confirmations"] = [{**a, "evidence": "Explicit synthetic account review"} for a in review["inventory"]["accounts"]]
        cert = issue_certificate(db, review, days=30, capabilities=set(CAPABILITIES) - {"health.goal_budget.read"})
    ledger.save_cert(cert)
    assert import_request(ledger, IMPORTS[0]).status_code == 200
    assert import_request(ledger, IMPORTS[1]).json()["skipped"] == 2
    with ledger.sessions() as db:
        assert db.query(Transaction).count() == 2
        assert db.get(Transaction, ("pierre", "existing")) is None
        assert db.get(Transaction, ("PIERRE", "existing")).economic_classification == "IGNORAR"
        assert db.query(GovernanceAuditLog).one().provider == "PIERRE"


def test_ambiguous_dual_namespace_is_denied_instead_of_merging_history(ledger):
    with ledger.sessions() as db:
        db.add(Account(provider="PIERRE", external_id="account-a", name="Ambiguous", type="BANK"))
        db.commit()
    before = ledger.snapshot()
    assert import_request(ledger, IMPORTS[0]).status_code == 403
    assert ledger.snapshot() == before and ledger.state.calls == []


@pytest.mark.asyncio
async def test_raw_http_boundary_parses_money_as_decimal_without_network(monkeypatch):
    import httpx
    from backend.domains.pierre.client import PierreHTTPClient
    monkeypatch.setattr(settings, "PIERRE_API_KEY", "synthetic-provider-only")
    factory = httpx.AsyncClient
    transport = httpx.MockTransport(lambda request: httpx.Response(
        200, content=b'{"success":true,"data":[{"amount":0.10}]}', request=request
    ))
    monkeypatch.setattr(httpx, "AsyncClient", lambda **kwargs: factory(transport=transport, **kwargs))
    payload = await PierreHTTPClient(base_url="https://example.test").get("synthetic")
    assert payload["data"][0]["amount"] == Decimal("0.10")
    assert isinstance(payload["data"][0]["amount"], Decimal)


def test_encoded_url_cannot_downgrade_a_history_capability_to_read(ledger):
    ledger.save_cert(ledger.cert.model_copy(update={"capabilities": frozenset({"read"})}))
    before = ledger.snapshot()
    assert ledger.client.get("/api/v1/governance/transactions/pierre/existing/h%69story", headers=ledger.headers).status_code == 403
    assert ledger.client.get("/api/v1/governance/audit-l%6fg", headers=ledger.headers).status_code == 403
    assert ledger.snapshot() == before


_MINOR01_FIELDS = ("account_name", "account_type", "category", "original_description")


@pytest.mark.parametrize("endpoint", IMPORTS)
@pytest.mark.parametrize("missing", [*( (field,) for field in _MINOR01_FIELDS ), _MINOR01_FIELDS, "omitted"])
def test_minor01_reimport_preserves_null_or_omitted_optional_values(ledger, endpoint, missing):
    with ledger.sessions() as db:
        db.get(Transaction, ("pierre", "existing")).category = "Existing category"
        db.commit()
    incoming = {**raw("existing", "12.34"), "category": "Existing category", "original_description": "Keep original"}
    for field in _MINOR01_FIELDS if missing == "omitted" else missing:
        if missing == "omitted":
            incoming.pop(field)
        else:
            incoming[field] = None
    ledger.state.payload["data"] = [incoming]
    response = import_request(ledger, endpoint)
    assert response.status_code == 200, response.text
    with ledger.sessions() as db:
        account = db.get(Account, ("pierre", "account-a"))
        existing = db.get(Transaction, ("pierre", "existing"))
        assert (account.name, account.type) == ("Reviewed A", "BANK")
        assert (existing.category, existing.original_description) == ("Existing category", "Keep original")
        assert existing.amount == Decimal("12.34") and existing.description == "Synthetic RAW"
        assert (existing.governance_status, existing.economic_classification, existing.notes) == ("CLASSIFIED", "IGNORAR", "Keep governance")
        assert db.query(GovernanceAuditLog).count() == 1
        assert db.query(GovernanceAuditLog).one().changed_by is None
        assert db.get(Category, ("pierre", "Uncategorized")) is None
    repeated = import_request(ledger, endpoint)
    assert repeated.status_code == 200 and repeated.json()["skipped"] == 1
    with ledger.sessions() as db:
        assert db.query(Transaction).count() == 1
        assert db.query(GovernanceAuditLog).count() == 1


@pytest.mark.parametrize("endpoint", IMPORTS)
def test_minor01_non_null_corrections_keep_existing_sync_contract(ledger, endpoint):
    ledger.state.payload["data"] = [{
        **raw("existing", "12.34"), "account_name": "Updated reviewed account", "account_type": "CREDIT",
        "category": "Updated private category", "original_description": "Supplied original description",
    }]
    assert import_request(ledger, endpoint).status_code == 200
    with ledger.sessions() as db:
        account = db.get(Account, ("pierre", "account-a"))
        existing = db.get(Transaction, ("pierre", "existing"))
        assert (account.name, account.type) == ("Updated reviewed account", "CREDIT")
        assert (existing.category, existing.original_description) == ("Updated private category", "Supplied original description")
        assert existing.economic_classification == "IGNORAR" and existing.notes == "Keep governance"
        assert db.query(GovernanceAuditLog).count() == 1


@pytest.mark.parametrize("endpoint", IMPORTS)
def test_minor01_new_transaction_with_null_optionals_uses_only_reviewed_account(ledger, endpoint):
    ledger.state.payload["data"] = [{**raw("new"), **{field: None for field in _MINOR01_FIELDS}}]
    assert import_request(ledger, endpoint).status_code == 200
    with ledger.sessions() as db:
        account = db.get(Account, ("pierre", "account-a"))
        new = db.get(Transaction, ("pierre", "new"))
        assert (account.name, account.type) == ("Reviewed A", "BANK")
        assert new.account_external_id == "account-a" and new.account_provider == "pierre"
        assert new.category is None and new.original_description is None
        assert new.description == "Synthetic RAW" and new.amount == Decimal("0.10")
        assert new.governance_status == "PENDING" and new.economic_classification is None
        assert db.get(Category, ("pierre", "Uncategorized")) is None
        assert db.query(Account).count() == 2 and db.query(GovernanceAuditLog).count() == 1


@pytest.mark.parametrize("field", ["description", "account_id", "amount"])
def test_minor01_required_null_without_legitimate_fallback_is_rejected(ledger, field):
    incoming = {**raw("new"), **{key: None for key in _MINOR01_FIELDS}, field: None}
    ledger.state.payload["data"] = [incoming]
    before = ledger.snapshot()
    assert import_request(ledger, IMPORTS[0]).status_code == 422
    assert ledger.snapshot() == before


def test_minor01_nulls_do_not_admit_an_uncertified_account(ledger):
    ledger.state.payload["data"] = [{**raw("new"), **{field: None for field in _MINOR01_FIELDS}, "account_id": "unknown"}]
    before = ledger.snapshot()
    assert import_request(ledger, IMPORTS[0]).status_code == 403
    assert ledger.snapshot() == before


@pytest.mark.parametrize("endpoint", IMPORTS)
def test_minor01_persistence_failure_rolls_back_null_reimport_and_new_transaction(ledger, monkeypatch, endpoint):
    ledger.state.payload["data"] = [
        {**raw("existing", "12.34"), **{field: None for field in _MINOR01_FIELDS}}, raw("new"),
    ]
    original = TransactionRepository.upsert
    def broken(self, db, data):
        if data["external_id"] == "new":
            raise RuntimeError("Synthetic failure after the existing row update")
        return original(self, db, data)
    monkeypatch.setattr(TransactionRepository, "upsert", broken)
    before = ledger.snapshot()
    assert import_request(ledger, endpoint).status_code == 502
    assert ledger.snapshot() == before


@pytest.fixture
def collision_ledger(ledger):
    """Seven exact keys, three collision pairs, history only under pierre.

    Counts are deliberately small synthetic analogues, not operational evidence.
    The seventh account's relationship to the others is never inferred.
    """
    with ledger.sessions() as db:
        db.add_all([
            Account(provider="PIERRE", external_id="account-a", name="Historical alias A", type="BANK"),
            Account(provider="PIERRE", external_id="account-b", name="Historical alias B", type="BANK"),
            Account(provider="PIERRE", external_id="account-c", name="Distinct upper", type="BANK"),
            Account(provider="pierre", external_id="account-c", name="Distinct lower", type="BANK"),
            Account(provider="pierre", external_id="account-d", name="Reviewed A", type="BANK"),
        ])
        db.flush()
        for txid, account_id in (("historical-b", "account-b"), ("seventh", "account-d")):
            db.add(Transaction(provider="pierre", external_id=txid, account_provider="pierre",
                               account_external_id=account_id, description="Synthetic historical RAW",
                               amount=Decimal("1.23"), currency="BRL", date=datetime(2026, 1, 12),
                               status="POSTED", type="DEBIT", governance_status="CLASSIFIED",
                               economic_classification="SAIDA", notes="Preserve historical decision"))
            db.add(GovernanceAuditLog(provider="pierre", external_id=txid, action="CREATE_CLASSIFICATION",
                                     after_json='{"economic_classification":"SAIDA"}'))
        db.commit()
        review = reviewed_inventory(db)
        review["connection_evidence"] = "Synthetic owner connection check"
        review["account_confirmations"] = [
            {**a, "evidence": f"Synthetic owner checked exact key {a['provider']}/{a['external_id']}"}
            for a in review["inventory"]["accounts"]
        ]
        review["account_collision_confirmations"] = [
            {"external_id": i, "relationship": relationship, "evidence": "Synthetic individual pair review",
             "import_provider": "pierre"}
            for i, relationship in (("account-a", "SAME_FINANCIAL_ACCOUNT"),
                                    ("account-b", "SAME_FINANCIAL_ACCOUNT"),
                                    ("account-c", "DISTINCT_FINANCIAL_ACCOUNTS"))
        ]
        cert = issue_certificate(db, review, days=30, capabilities=set(CAPABILITIES) - {"health.goal_budget.read"})
    ledger.review, ledger.cert = review, cert
    ledger.save_cert(cert)
    return ledger


def test_collision_prepare_preserves_all_seven_keys_and_database(collision_ledger, tmp_path, monkeypatch):
    ledger = collision_ledger
    before = ledger.snapshot()
    before_bytes = ledger.path.read_bytes()
    monkeypatch.setattr(settings, "DATABASE_URL", f"sqlite+aiosqlite:///{ledger.path.as_posix()}")
    path = tmp_path / "collision-review.json"
    assert certify_main(["prepare", "--review", str(path)]) == 0
    review = json.loads(path.read_text(encoding="utf-8"))
    assert review["inventory"] == ledger.review["inventory"]
    assert len(review["account_confirmations"]) == 7
    assert len(review["account_collision_confirmations"]) == 3
    assert all(c["relationship"] == "PENDING OWNER REVIEW" and c["import_provider"] is None
               for c in review["account_collision_confirmations"])
    assert (review["inventory"]["transaction_count"], review["inventory"]["audit_count"]) == (3, 3)
    assert ledger.snapshot() == before and ledger.path.read_bytes() == before_bytes
    assert ledger.state.calls == []
    ledger.cert_path.unlink()  # Disposable synthetic certificate only.
    args = ["certify", "--review", str(path), "--capability", "import",
            "--confirm-reviewed-accounts", "--confirm-reviewed-connection"]
    assert certify_main(args) == 1
    path.write_text(json.dumps(ledger.review), encoding="utf-8")
    assert certify_main(args) == 0
    signed = json.loads(ledger.cert_path.read_text(encoding="utf-8"))["payload"]
    assert signed["account_collision_confirmations"] == ledger.review["account_collision_confirmations"]
    assert len(signed["accounts"]) == 7
    assert ledger.snapshot() == before and ledger.path.read_bytes() == before_bytes


@pytest.mark.parametrize("failure", ["missing-account", "account-evidence", "missing-pair", "pending-pair",
                                     "pair-evidence", "duplicate-pair", "unknown-pair", "missing-import-route"])
def test_collision_certify_requires_every_individual_and_pair_decision(collision_ledger, failure):
    ledger = collision_ledger
    review = json.loads(json.dumps(ledger.review))
    if failure == "missing-account":
        review["account_confirmations"].pop()
    elif failure == "account-evidence":
        review["account_confirmations"][0]["evidence"] = "PENDING OWNER REVIEW"
    elif failure == "missing-pair":
        review.pop("account_collision_confirmations")
    elif failure == "pending-pair":
        review["account_collision_confirmations"][0]["relationship"] = "PENDING OWNER REVIEW"
    elif failure == "pair-evidence":
        review["account_collision_confirmations"][0]["evidence"] = "  "
    elif failure == "duplicate-pair":
        review["account_collision_confirmations"].append(review["account_collision_confirmations"][0])
    elif failure == "unknown-pair":
        review["account_collision_confirmations"][0]["external_id"] = "account-d"
    else:
        review["account_collision_confirmations"][0]["import_provider"] = None
    before = ledger.snapshot()
    with ledger.sessions() as db, pytest.raises(ValueError):
        issue_certificate(db, review, days=30, capabilities=set(CAPABILITIES) - {"health.goal_budget.read"})
    assert ledger.snapshot() == before


def test_collision_read_only_review_can_leave_import_binding_unknown(collision_ledger):
    ledger = collision_ledger
    for collision in ledger.review["account_collision_confirmations"]:
        collision["import_provider"] = None
    with ledger.sessions() as db:
        cert = issue_certificate(db, ledger.review, days=30, capabilities={"read"})
    ledger.save_cert(cert)
    assert len(ledger.client.get("/api/v1/accounts", headers=ledger.headers).json()) == 7
    assert import_request(ledger, IMPORTS[0]).status_code == 403
    assert ledger.state.calls == []


@pytest.mark.parametrize("endpoint", IMPORTS)
def test_collision_import_preserves_exact_keys_raw_governance_and_history(collision_ledger, endpoint):
    ledger = collision_ledger
    with ledger.sessions() as db:
        upper_before = [(a.external_id, a.name, a.type) for a in db.query(Account).filter_by(provider="PIERRE")]
        audits_before = [tuple(getattr(a, c.name) for c in GovernanceAuditLog.__table__.columns)
                         for a in db.query(GovernanceAuditLog).order_by(GovernanceAuditLog.id)]
        old = db.get(Transaction, ("pierre", "existing"))
        old.extra_json = '{"retained_raw":"synthetic"}'
        old.category = "Existing category"
        db.commit()
    ledger.state.payload["data"] += [
        {**raw("new-c"), "account_id": "account-c"},
        {**raw("seventh", "1.23"), "account_id": "account-d", "account_name": "Reviewed A"},
    ]
    response = import_request(ledger, endpoint)
    assert response.status_code == 200, response.text
    assert import_request(ledger, endpoint).json()["skipped"] == 4
    with ledger.sessions() as db:
        assert db.query(Account).count() == 7 and db.query(Transaction).count() == 5
        assert [(a.external_id, a.name, a.type) for a in db.query(Account).filter_by(provider="PIERRE")] == upper_before
        assert [tuple(getattr(a, c.name) for c in GovernanceAuditLog.__table__.columns)
                for a in db.query(GovernanceAuditLog).order_by(GovernanceAuditLog.id)] == audits_before
        old = db.get(Transaction, ("pierre", "existing"))
        assert (old.account_provider, old.account_external_id) == ("pierre", "account-a")
        assert old.economic_classification == "IGNORAR" and old.notes == "Keep governance"
        assert old.original_description == "Keep original"
        assert json.loads(old.extra_json)["retained_raw"] == "synthetic"
        assert db.get(Transaction, ("pierre", "seventh")).account_external_id == "account-d"
        assert all(t.account_provider == "pierre" for t in db.query(Transaction))


@pytest.mark.parametrize("relationship_id", ["account-a", "account-c"])
@pytest.mark.parametrize("namespace", ["pierre", "PIERRE"])
def test_collision_new_import_uses_only_signed_route(collision_ledger, relationship_id, namespace):
    ledger = collision_ledger
    for collision in ledger.review["account_collision_confirmations"]:
        if collision["external_id"] == relationship_id:
            collision["import_provider"] = namespace
    with ledger.sessions() as db:
        ledger.save_cert(issue_certificate(db, ledger.review, days=30, capabilities=set(CAPABILITIES) - {"health.goal_budget.read"}))
    # An arbitrary payload namespace is not authorization; the signed binding is.
    ledger.state.payload["data"] = [{**raw("brand-new"), "account_id": relationship_id,
                                      "account_provider": "untrusted", "account_name": "Explicit RAW update"}]
    assert import_request(ledger, IMPORTS[0]).status_code == 200
    assert import_request(ledger, IMPORTS[1]).json()["skipped"] == 1
    with ledger.sessions() as db:
        tx = db.get(Transaction, (namespace, "brand-new"))
        assert (tx.account_provider, tx.account_external_id) == (namespace, relationship_id)
        assert db.get(Transaction, ("PIERRE" if namespace == "pierre" else "pierre", "brand-new")) is None
        assert db.query(Account).count() == 7


@pytest.mark.parametrize("endpoint", IMPORTS)
def test_equivalence_never_moves_historical_transaction_to_other_namespace(collision_ledger, endpoint):
    ledger = collision_ledger
    ledger.review["account_collision_confirmations"][0]["import_provider"] = "PIERRE"
    with ledger.sessions() as db:
        ledger.save_cert(issue_certificate(db, ledger.review, days=30, capabilities=set(CAPABILITIES) - {"health.goal_budget.read"}))
    before = ledger.snapshot()
    assert import_request(ledger, endpoint).status_code == 403
    assert ledger.snapshot() == before


@pytest.mark.parametrize("failure", ["unknown-account", "persist", "tampered", "revoked", "missing-decisions",
                                     "unsigned-route", "generation"])
@pytest.mark.parametrize("endpoint", IMPORTS)
def test_collision_fail_closed_and_atomic_rollback(collision_ledger, monkeypatch, failure, endpoint):
    ledger = collision_ledger
    if failure == "unknown-account":
        ledger.state.payload["data"][1]["account_id"] = "unknown"
    elif failure == "persist":
        original = TransactionRepository.upsert
        def broken(self, db, data):
            if data["external_id"] == "new":
                raise RuntimeError("Synthetic failure after RAW update")
            return original(self, db, data)
        monkeypatch.setattr(TransactionRepository, "upsert", broken)
    elif failure == "tampered":
        value = json.loads(ledger.cert_path.read_text(encoding="utf-8"))
        value["payload"]["account_collision_confirmations"][0]["import_provider"] = "PIERRE"
        ledger.cert_path.write_text(json.dumps(value), encoding="utf-8")
    elif failure == "revoked":
        ledger.save_cert(ledger.cert.model_copy(update={"revoked": True}))
    elif failure == "unsigned-route":
        collisions = tuple(c.model_copy(update={"import_provider": None})
                           for c in ledger.cert.account_collision_confirmations)
        ledger.save_cert(ledger.cert.model_copy(update={"account_collision_confirmations": collisions}))
    elif failure == "generation":
        marker = json.loads(ledger.marker.read_text(encoding="utf-8"))
        marker["generation"] = str(uuid4())
        ledger.marker.write_text(json.dumps(marker), encoding="utf-8")
    else:
        ledger.save_cert(ledger.cert.model_copy(update={"account_collision_confirmations": ()}))
    before = ledger.snapshot()
    assert import_request(ledger, endpoint).status_code == (502 if failure == "persist" else 403)
    assert ledger.snapshot() == before
    if failure in {"tampered", "revoked", "missing-decisions", "unsigned-route", "generation"}:
        assert ledger.state.calls == []


def test_collision_reads_filters_and_governance_use_composite_identity(collision_ledger):
    ledger = collision_ledger
    base = "/api/v1/governance/transactions"
    assert ledger.client.get(base + "?account_external_id=account-a", headers=ledger.headers).status_code == 422
    assert ledger.client.get(base + "?account_provider=pierre", headers=ledger.headers).status_code == 422
    upper = ledger.client.get(base + "?account_external_id=account-a&account_provider=PIERRE", headers=ledger.headers)
    assert upper.status_code == 200 and upper.json()["total"] == 0
    lower = ledger.client.get(base + "?account_external_id=account-a&account_provider=pierre", headers=ledger.headers)
    assert lower.status_code == 200 and lower.json()["total"] == 1
    assert lower.json()["items"][0]["raw"]["account_name"] == "Reviewed A"
    assert lower.json()["items"][0]["raw"]["account_provider"] == "pierre"
    txs = ledger.client.get("/api/v1/transactions", headers=ledger.headers).json()
    assert all(t["account_provider"] == "pierre" for t in txs)
    before = ledger.snapshot()
    assert ledger.client.patch(base + "/PIERRE/existing/classify", headers=ledger.headers,
                               json={"economic_classification": "SAIDA"}).status_code == 404
    assert ledger.client.get(base + "/PIERRE/existing/history", headers=ledger.headers).status_code == 404
    with ledger.sessions() as db:
        audit_id = db.query(GovernanceAuditLog).filter_by(external_id="existing").one().id
    assert ledger.client.post(base + f"/PIERRE/existing/rollback/{audit_id}", headers=ledger.headers).status_code == 404
    assert ledger.snapshot() == before
    assert ledger.client.patch(base + "/pierre/existing/classify", headers=ledger.headers,
                               json={"economic_classification": "SAIDA"}).status_code == 200
    with ledger.sessions() as db:
        assert db.get(Transaction, ("pierre", "historical-b")).notes == "Preserve historical decision"
        assert db.get(Transaction, ("pierre", "seventh")).account_external_id == "account-d"
        assert db.query(GovernanceAuditLog).count() == 4


@pytest.mark.parametrize("account_index", range(7))
def test_collision_each_of_seven_accounts_requires_its_own_evidence(collision_ledger, account_index):
    ledger = collision_ledger
    ledger.review["account_confirmations"][account_index]["evidence"] = ""
    with ledger.sessions() as db, pytest.raises(ValueError):
        issue_certificate(db, ledger.review, days=30, capabilities={"read"})


def test_collision_transaction_identity_ambiguity_remains_denied(collision_ledger):
    ledger = collision_ledger
    with ledger.sessions() as db:
        db.add(Transaction(provider="PIERRE", external_id="existing", account_provider="PIERRE",
                           account_external_id="account-a", description="Separate synthetic transaction",
                           amount=Decimal("9.87"), currency="BRL", date=datetime(2026, 1, 12),
                           status="POSTED", type="DEBIT"))
        db.commit()
    before = ledger.snapshot()
    assert import_request(ledger, IMPORTS[0]).status_code == 403
    assert ledger.snapshot() == before and ledger.state.calls == []


def test_preexisting_v1_certificate_without_collisions_remains_compatible(ledger):
    from backend.application.services.local_ledger_scope import fingerprint
    value = envelope(ledger.cert)
    value["payload"].pop("account_collision_confirmations")
    value["signature"] = fingerprint("local-ledger-certificate-v1", value["payload"])
    ledger.cert_path.write_text(json.dumps(value), encoding="utf-8")
    assert ledger.client.get("/api/v1/accounts", headers=ledger.headers).status_code == 200


@pytest.mark.parametrize("violation", ["category-namespace", "audit-namespace", "orphan-composite-account"])
def test_collision_inventory_keeps_other_integrity_guards(collision_ledger, violation):
    ledger = collision_ledger
    if violation == "orphan-composite-account":
        # Only this disposable fixture: SQLite permits modeling legacy corruption
        # through a separate connection without foreign-key enforcement.
        with sqlite3.connect(ledger.path) as db:
            db.execute("UPDATE transactions SET account_provider = 'PIERRE', account_external_id = 'account-d' "
                       "WHERE provider = 'pierre' AND external_id = 'existing'")
    else:
        with ledger.sessions() as db:
            if violation == "category-namespace":
                db.add(Category(provider="unknown", name="Synthetic foreign category"))
            else:
                db.add(GovernanceAuditLog(provider="PIERRE", external_id="existing", action="ROLLBACK"))
            db.commit()
    before = ledger.snapshot()
    assert import_request(ledger, IMPORTS[0]).status_code == 403
    assert ledger.snapshot() == before and ledger.state.calls == []


@pytest.mark.parametrize("endpoint", IMPORTS)
def test_date_filter_reproduces_276_rows_with_eight_older_rows(ledger, endpoint):
    # Entirely synthetic: reproduce observed counts and distances, never real RAW.
    inside = [raw(f"inside-{i}") for i in range(268)]
    outside = [{**raw(f"outside-{i}"), "date": (datetime(2026, 1, 1) - timedelta(days=days)).isoformat(),
                "account_name": "Must not update reviewed account", "category": "Outside only"}
               for i, days in enumerate((28, 28, 28, 20, 21, 28, 28, 28))]
    ledger.state.payload = {"success": True, "data": inside + outside, "count": 276}
    response = import_request(ledger, endpoint)
    assert response.status_code == 200, response.text
    result = response.json()
    assert result.get("transactions", result.get("imported")) == 268
    assert result["out_of_range"] == 8 and result["skipped"] == 0
    assert result.get("success", result.get("status") == "success")
    assert ledger.state.date_requests == [(("2026-01-01", "2026-01-31"), {})]
    with ledger.sessions() as db:
        assert db.query(Transaction).count() == 269  # Existing history plus 268.
        assert db.query(Transaction).filter(Transaction.external_id.like("outside-%")).count() == 0
        assert db.query(Category).filter_by(name="Outside only").count() == 0
        assert db.get(Account, ("pierre", "account-a")).name == "Reviewed A"
        run = db.query(SyncLogModel).one()
        assert run.transactions_synced == 268
        assert run.provider_metadata["date_filter"] == {
            "basis": "raw.date/civil-date-as-supplied", "inclusive": True,
            "start": "2026-01-01", "end": "2026-01-31", "received_rows": 276,
            "validated_unique_transactions": 276, "selected_transactions": 268,
            "excluded_out_of_range": 8,
        }
        assert all(e["external_id"].startswith("inside-") for e in run.provider_metadata["effects"])
        assert db.get(Transaction, ("pierre", "inside-0")).amount == Decimal("0.10")
    repeated = import_request(ledger, endpoint)
    assert repeated.status_code == 200
    assert repeated.json()["skipped"] == 268 and repeated.json()["out_of_range"] == 8
    with ledger.sessions() as db:
        assert db.query(Transaction).count() == 269
        assert db.query(GovernanceAuditLog).count() == 1


@pytest.mark.parametrize("endpoint", IMPORTS)
@pytest.mark.parametrize("raw_date,included", [
    ("2026-01-01", True), ("2026-01-31", True),
    ("2026-01-01T00:00:00Z", True), ("2026-01-31T23:59:59.999999Z", True),
    ("2026-01-01T00:00:00+14:00", True), ("2026-01-31T23:59:59-12:00", True),
    ("2025-12-31T23:59:59-03:00", False), ("2026-02-01T00:00:00+14:00", False),
    ("2026-01-12T12:30:00", True),
])
def test_date_filter_uses_inclusive_raw_civil_date_without_timezone_shift(ledger, endpoint, raw_date, included):
    # purchaseDate deliberately disagrees; it must never determine inclusion.
    purchase = "2025-12-01T10:00:00-03:00" if included else "2026-01-12T10:00:00-03:00"
    ledger.state.payload["data"] = [{**raw("boundary"), "date": raw_date,
                                     "credit_card_data": {"purchaseDate": purchase},
                                     "synthetic_raw": {"untouched": "original-text"}}]
    response = import_request(ledger, endpoint)
    assert response.status_code == 200, response.text
    assert response.json()["out_of_range"] == int(not included)
    with ledger.sessions() as db:
        tx = db.get(Transaction, ("pierre", "boundary"))
        assert (tx is not None) == included
        if included:
            assert tx.date == datetime.fromisoformat(raw_date.replace("Z", "+00:00")).replace(tzinfo=None)
            assert tx.purchase_date == datetime.fromisoformat(purchase).replace(tzinfo=None)
            assert tx.amount == Decimal("0.10")
            assert json.loads(tx.extra_json)["synthetic_raw"] == {"untouched": "original-text"}


@pytest.mark.parametrize("endpoint", IMPORTS)
def test_date_filter_empty_selection_preserves_existing_raw_and_governance(ledger, endpoint):
    with ledger.sessions() as db:
        financial_before = [(t.external_id, t.description, t.amount, t.date, t.economic_classification)
                            for t in db.query(Transaction)]
    ledger.state.payload["data"] = [{**raw("existing", "88.88"), "date": "2025-12-31"},
                                     {**raw("future"), "date": "2026-02-01"}]
    response = import_request(ledger, endpoint)
    assert response.status_code == 200, response.text
    result = response.json()
    assert result.get("transactions", result.get("imported")) == 0
    assert result["out_of_range"] == 2 and result["skipped"] == 0
    with ledger.sessions() as db:
        assert [(t.external_id, t.description, t.amount, t.date, t.economic_classification)
                for t in db.query(Transaction)] == financial_before
        assert db.query(GovernanceAuditLog).count() == 1
        run = db.query(SyncLogModel).one()
        assert run.transactions_synced == run.accounts_synced == run.categories_synced == 0
        assert run.provider_metadata["effects"] == []


@pytest.mark.parametrize("endpoint", IMPORTS)
@pytest.mark.parametrize("failure", ["date", "purchase-date", "unknown-account", "money", "float",
                                     "missing-field", "duplicate-outside", "duplicate-inside"])
def test_date_filter_never_hides_invalid_or_conflicting_outside_rows(ledger, endpoint, failure):
    outside = {**raw("outside"), "date": "2025-12-31"}
    if failure == "date":
        outside["date"] = "invalid"
    elif failure == "purchase-date":
        outside["credit_card_data"] = {"purchaseDate": "invalid"}
    elif failure == "unknown-account":
        outside["account_id"] = "unknown"
    elif failure == "money":
        outside["amount"] = "NaN"
    elif failure == "float":
        outside["amount"] = 0.1
    elif failure == "missing-field":
        outside.pop("status")
    elif failure == "duplicate-inside":
        outside["id"] = "new"
    else:
        ledger.state.payload["data"].append({**outside, "amount": "0.20"})
    ledger.state.payload["data"].append(outside)
    before = ledger.snapshot()
    response = import_request(ledger, endpoint)
    assert response.status_code == (403 if failure == "unknown-account" else 422), response.text
    assert ledger.snapshot() == before


@pytest.mark.parametrize("endpoint", IMPORTS)
@pytest.mark.parametrize("metadata", [
    {"partial": True}, {"has_more": True}, {"next_cursor": "synthetic"}, {"next_page": 2},
    {"errors": ["synthetic"]}, {"success": False}, {"total": 9}, {"count": 9}, {"count": True},
])
def test_date_filter_keeps_complete_response_gates(ledger, endpoint, metadata):
    ledger.state.payload["data"].append({**raw("outside"), "date": "2025-12-31"})
    ledger.state.payload.update(metadata)
    before = ledger.snapshot()
    assert import_request(ledger, endpoint).status_code == 422
    assert ledger.snapshot() == before


@pytest.mark.parametrize("endpoint", IMPORTS)
def test_date_filter_mixed_response_rolls_back_all_effects_on_failure(ledger, monkeypatch, endpoint):
    ledger.state.payload["data"].append({**raw("outside"), "date": "2025-12-31"})
    original = TransactionRepository.upsert
    def broken(self, db, data):
        if data["external_id"] == "new":
            raise RuntimeError("Synthetic failure after existing RAW update")
        return original(self, db, data)
    monkeypatch.setattr(TransactionRepository, "upsert", broken)
    before = ledger.snapshot()
    assert import_request(ledger, endpoint).status_code == 502
    assert ledger.snapshot() == before


@pytest.mark.parametrize("endpoint", IMPORTS)
def test_date_filter_preserves_three_signed_namespace_routes(collision_ledger, endpoint):
    ledger = collision_ledger
    ledger.state.payload["data"] = [
        {**raw(f"new-{account}"), "account_id": account} for account in ("account-a", "account-b", "account-c")
    ] + [{**raw("outside"), "account_id": "account-c", "date": "2025-12-31"}]
    response = import_request(ledger, endpoint)
    assert response.status_code == 200, response.text
    assert response.json()["out_of_range"] == 1
    with ledger.sessions() as db:
        assert db.query(Account).count() == 7
        for account in ("account-a", "account-b", "account-c"):
            tx = db.get(Transaction, ("pierre", f"new-{account}"))
            assert (tx.account_provider, tx.account_external_id) == ("pierre", account)
            assert db.get(Transaction, ("PIERRE", f"new-{account}")) is None
        assert db.get(Transaction, ("pierre", "outside")) is None
    assert import_request(ledger, endpoint).json()["skipped"] == 3


def test_date_filter_does_not_hide_existing_namespace_conflict(collision_ledger):
    ledger = collision_ledger
    ledger.review["account_collision_confirmations"][0]["import_provider"] = "PIERRE"
    with ledger.sessions() as db:
        ledger.save_cert(issue_certificate(db, ledger.review, days=30, capabilities=set(CAPABILITIES) - {"health.goal_budget.read"}))
    ledger.state.payload["data"] = [{**raw("existing"), "date": "2025-12-31"}]
    before = ledger.snapshot()
    assert import_request(ledger, IMPORTS[0]).status_code == 403
    assert ledger.snapshot() == before


def test_connector_sends_documented_date_query_parameters(monkeypatch):
    import asyncio
    import httpx
    from backend.domains.pierre.connector import PierreConnector
    from backend.domains.pierre import client as client_module
    monkeypatch.setattr(settings, "PIERRE_API_KEY", "synthetic-only-not-real")
    observed = []
    def handle(request):
        observed.append(request)
        return httpx.Response(200, json={"success": True, "data": [], "count": 0})
    original_client = httpx.AsyncClient
    monkeypatch.setattr(client_module.httpx, "AsyncClient", lambda **kwargs: original_client(
        **kwargs, transport=httpx.MockTransport(handle)))
    result = asyncio.run(PierreConnector().get_transactions("2026-01-01", "2026-01-31"))
    assert result["success"] is True
    assert len(observed) == 1 and observed[0].method == "GET"
    assert observed[0].url.path == "/tools/api/get-transactions"
    assert dict(observed[0].url.params) == {"format": "raw", "startDate": "2026-01-01", "endDate": "2026-01-31"}


@pytest.mark.parametrize("endpoint", IMPORTS)
def test_date_filter_default_window_is_sent_to_provider(ledger, monkeypatch, endpoint):
    from datetime import date
    class FixedDate(date):
        @classmethod
        def today(cls):
            return cls(2026, 11, 1)
    monkeypatch.setattr(pipeline, "date", FixedDate)
    ledger.state.payload["data"] = [{**raw("inside"), "date": "2026-08-03T00:00:00Z"}]
    response = ledger.client.post(endpoint, headers=ledger.headers,
                                  **({"json": {"start_date": None, "end_date": None}}
                                     if endpoint.endswith("/import") else {}))
    assert response.status_code == 200, response.text
    assert ledger.state.date_requests == [(("2026-08-03", "2026-11-01"), {})]
    assert response.json()["date_range_start"] == "2026-08-03"
    assert response.json()["date_range_end"] == "2026-11-01"


def test_date_filter_counts_validated_unique_ids_separately_from_received_rows(ledger):
    outside = {**raw("outside"), "date": "2025-12-31"}
    ledger.state.payload = {"success": True, "data": [raw("new"), outside, outside.copy()], "count": 3}
    result = import_request(ledger, IMPORTS[0])
    assert result.status_code == 200, result.text
    assert result.json()["transactions"] == 1 and result.json()["out_of_range"] == 1
    with ledger.sessions() as db:
        metadata = db.query(SyncLogModel).one().provider_metadata["date_filter"]
        assert metadata["received_rows"] == 3 and metadata["validated_unique_transactions"] == 2


@pytest.mark.parametrize("endpoint", IMPORTS)
@pytest.mark.parametrize("reverse", [False, True])
def test_date_filter_rejects_same_id_and_instant_with_conflicting_civil_dates(ledger, endpoint, reverse):
    # These datetimes compare equal in Python but fall in different civil months.
    rows = [{**raw("same-id"), "date": value} for value in (
        "2025-12-31T23:00:00-03:00", "2026-01-01T02:00:00Z")]
    ledger.state.payload["data"] = list(reversed(rows)) if reverse else rows
    before = ledger.snapshot()
    assert import_request(ledger, endpoint).status_code == 422
    assert ledger.snapshot() == before

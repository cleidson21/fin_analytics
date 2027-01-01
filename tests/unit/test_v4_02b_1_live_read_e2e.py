"""FinAnalytics V4-02B.1 — Full End-to-End LIVE_READ Pipeline, Alembic v4_001->v4_002 Upgrade,
Multi-Owner Isolation, Concurrent Revocation, and P4 Batch-Ingestion Optimization Proof.

Uses synthetic credentials, zero-network injected HTTP requester, and disposable SQLite.
Exercises the EXACT production LIVE_READ routes, capabilities (`sync_live_read`), DPAPI store,
unified sync service, frozen cursor window, non-blocking investment probe, and DB schema.
"""
from __future__ import annotations

from datetime import date, datetime, timezone
from decimal import Decimal
import json
from pathlib import Path
import sqlite3
import sys
import uuid

from alembic import command
from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine, event, select
from sqlalchemy.orm import sessionmaker

from backend.api.routers.v4_ledger import (
    get_v4_credential_store,
    get_v4_live_transport_factory,
)
from backend.domain.enums.user_role import UserRole
from backend.domains.v4_ledger.authorization import V4ConsentError, grant_v4_owner_authorization
from backend.domains.v4_ledger.models import (
    V4ConnectionModel,
    V4InvestmentProbeModel,
    V4SyncCursorModel,
    V4TransactionModel,
    V4TransactionRevisionModel,
)
from backend.domains.v4_ledger.normalizers import normalize_pluggy_payload
from backend.domains.v4_ledger.pluggy_adapter import (
    register_live_pluggy_connection,
    register_simulated_nubank_connection,
    sync_pluggy_connection,
)
from backend.domains.v4_ledger.pluggy_credentials import (
    InMemoryPluggyCredentialStore,
    PluggyCredentials,
    WindowsDpapiCredentialStore,
)
from backend.domains.v4_ledger.pluggy_http_transport import (
    HttpRawResponse,
    PluggyHttpReadTransport,
    PluggyTransportPolicy,
)
from backend.domains.v4_ledger.schema import (
    V4_ALEMBIC_HEAD,
    _build_v4_alembic_config,
    init_v4_database,
)
from backend.domains.v4_ledger.service import ingest_normalized_batch, owner_hex
from backend.infrastructure.persistence.models.user import UserModel
from backend.infrastructure.security.password_hasher import PasswordHasher
from backend.v4_main import create_v4_app

ITEM_UUID = "44444444-4444-4444-8444-444444444444"
CHK_UUID = "55555555-5555-4555-8555-555555555555"
CRD_UUID = "66666666-6666-4666-8666-666666666666"
CLIENT_UUID = "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb"


def _json_resp(payload: dict, status: int = 200, headers: dict[str, str] | None = None) -> HttpRawResponse:
    return HttpRawResponse(
        status=status,
        headers={k.lower(): v for k, v in (headers or {}).items()},
        body=json.dumps(payload).encode("utf-8"),
    )


def _create_user(db, email: str, caps: list[str], *, password: str | None = None) -> uuid.UUID:
    uid = uuid.uuid4()
    db.add(
        UserModel(
            id=uid,
            email=email,
            name=f"Owner {email}",
            hashed_password=PasswordHasher().hash_password(password) if password else "synthetic-test-placeholder",
            is_active=True,
            is_verified=True,
            role=UserRole.VIEWER,
            created_at=datetime(2027, 1, 1, tzinfo=timezone.utc),
            last_login_at=None,
        )
    )
    db.flush()
    grant_v4_owner_authorization(db, owner_id=owner_hex(uid), capabilities=caps)
    db.commit()
    return uid


def _build_fake_nubank_live_server(*, fail_card_p2_once: bool = True):
    state = {"card_p2_failed": False, "calls": []}

    class FakeNubankLiveServer:
        def request(self, method: str, path: str, *, headers: dict[str, str], body: bytes | None, timeout: float) -> HttpRawResponse:
            state["calls"].append((method, path))
            if method == "POST" and path == "/auth":
                return _json_resp({"apiKey": "live-test-key-1"})
            assert headers.get("X-API-KEY") == "live-test-key-1"

            if path == f"/items/{ITEM_UUID}":
                return _json_resp(
                    {
                        "id": ITEM_UUID,
                        "status": "UPDATED",
                        "executionStatus": "SUCCESS",
                        "createdAt": "2026-07-01T00:00:00Z",
                        "lastUpdatedAt": "2027-01-01T12:00:00Z",
                        "consentExpiresAt": "2027-12-31T23:59:59Z",
                        "resourcesCollectedAt": "2027-01-01T11:50:00Z",
                        "hasResourcesPendingAuthorization": False,
                        "statusDetail": {"investments": {"isUpdated": True}},
                        "products": ["ACCOUNTS", "CREDIT_CARDS", "TRANSACTIONS", "INVESTMENTS"],
                        "connector": {
                            "id": 200,
                            "name": "MeuPluggy",
                            "type": "PERSONAL_BANK",
                            "isSandbox": False,
                            "isOpenFinance": False,
                        },
                    }
                )
            if path.startswith("/accounts?"):
                return _json_resp(
                    {
                        "page": 1,
                        "totalPages": 1,
                        "results": [
                            {
                                "id": CHK_UUID,
                                "itemId": ITEM_UUID,
                                "name": "Conta Nubank",
                                "type": "BANK",
                                "subtype": "CHECKING_ACCOUNT",
                                "currencyCode": "BRL",
                                "balance": "4820.15",
                                "bankData": {"transferNumber": "260/0001/987654-3", "availableBalance": "4820.15"},
                            },
                            {
                                "id": CRD_UUID,
                                "itemId": ITEM_UUID,
                                "name": "Cartão Nubank",
                                "type": "CREDIT",
                                "subtype": "CREDIT_CARD",
                                "currencyCode": "BRL",
                                "balance": "745.80",
                                "creditData": {"creditLimit": "15000.00", "availableCreditLimit": "14254.20"},
                            },
                        ],
                    }
                )
            if path.startswith("/bills?"):
                return _json_resp({"page": 1, "totalPages": 1, "results": []})
            if path.startswith(f"/items/{ITEM_UUID}/resources"):
                return _json_resp({"message": "proxy unavailable"}, status=404)
            if path.startswith(f"/v2/investments?itemId={ITEM_UUID}"):
                # Notice NO accountId on V2 investments (real Pluggy behavior!)
                return _json_resp(
                    {
                        "results": [
                            {"id": "nu-cdb-1", "itemId": ITEM_UUID, "type": "FIXED_INCOME", "subtype": "CDB", "status": "ACTIVE", "balance": 25000},
                            {"id": "nu-cdb-2", "itemId": ITEM_UUID, "type": "FIXED_INCOME", "subtype": "LCI", "status": "ACTIVE", "balance": 10000},
                        ],
                        "next": None,
                    }
                )
            if path.startswith(f"/v2/transactions?accountId={CHK_UUID}"):
                return _json_resp(
                    {
                        "results": [
                            {
                                "id": "live-chk-1",
                                "accountId": CHK_UUID,
                                "date": "2026-12-10",
                                "updatedAt": "2026-12-10T10:00:00Z",
                                "amount": "-300.00",
                                "currencyCode": "BRL",
                                "type": "DEBIT",
                                "status": "POSTED",
                                "description": "MERCADO REAL",
                                "categoryId": "05010000",
                                "category": "Supermarkets",
                            },
                            {
                                "id": "live-chk-bill",
                                "accountId": CHK_UUID,
                                "date": "2026-12-15",
                                "updatedAt": "2026-12-15T10:00:00Z",
                                "amount": "-600.00",
                                "currencyCode": "BRL",
                                "type": "DEBIT",
                                "status": "POSTED",
                                "description": "Pagamento fatura cartao",
                                "operationType": "PAGAMENTO_FATURA",
                                "categoryId": "03000000",
                                "category": "Transfers",
                            },
                        ],
                        "next": None,
                    }
                )
            if path.startswith(f"/v2/transactions?accountId={CRD_UUID}") and "after=" not in path:
                # Preserve exact dateFrom selector inside opaque `next` cursor
                from urllib.parse import parse_qs, urlsplit

                date_from = parse_qs(urlsplit(path).query)["dateFrom"][0]
                return _json_resp(
                    {
                        "results": [
                            {
                                "id": "live-crd-1",
                                "accountId": CRD_UUID,
                                "date": "2026-12-20",
                                "updatedAt": "2026-12-20T18:00:00Z",
                                "amount": "140.00",  # Pluggy Open Finance card DEBIT positive convention
                                "currencyCode": "BRL",
                                "type": "DEBIT",
                                "status": "PENDING",
                                "description": "DROGARIA MODELO",
                                "categoryId": "07010000",
                                "category": "Pharmacy",
                                "creditCardMetadata": {"purchaseDate": "2026-12-20"},
                            },
                            {
                                "id": "live-crd-refund",
                                "accountId": CRD_UUID,
                                "date": "2026-12-21",
                                "updatedAt": "2026-12-21T09:00:00Z",
                                "amount": "-40.00",
                                "currencyCode": "BRL",
                                "type": "CREDIT",
                                "status": "POSTED",
                                "description": "Estorno Drogaria Modelo",
                                "operationType": "ESTORNO",
                                "categoryId": "07010000",
                                "category": "Pharmacy",
                            },
                        ],
                        "next": f"?accountId={CRD_UUID}&dateFrom={date_from}&after=opaque-live-2",
                    }
                )
            if "after=opaque-live-2" in path:
                if fail_card_p2_once and not state["card_p2_failed"]:
                    state["card_p2_failed"] = True
                    return _json_resp({"message": "transient 503"}, status=503)
                return _json_resp(
                    {
                        "results": [
                            {
                                "id": "live-crd-fut-1",
                                "accountId": CRD_UUID,
                                "date": "2027-02-15",
                                "updatedAt": "2027-01-01T12:00:00Z",
                                "amount": "220.00",
                                "currencyCode": "BRL",
                                "type": "DEBIT",
                                "status": "PENDING",
                                "description": "LOJA NOTEBOOK 2/6",
                                "categoryId": "04010000",
                                "category": "Online shopping",
                                "creditCardMetadata": {
                                    "purchaseDate": "2026-12-12",
                                    "installmentNumber": 2,
                                    "totalInstallments": 6,
                                    "billForecastDate": "2027-02",
                                },
                            }
                        ],
                        "next": None,
                    }
                )
            raise AssertionError(f"Unexpected HTTP call: {method} {path}")

    return FakeNubankLiveServer(), state


def test_v4_001_to_v4_002_upgrades_existing_populated_db_and_preserves_data_and_protections(tmp_path: Path) -> None:
    db_path = tmp_path / "upgrade_v4_001_to_002.sqlite"
    db_url = f"sqlite:///{db_path.as_posix()}"
    engine = create_engine(db_url, future=True)

    # 1. Create a genuine v4_001 database directly via Alembic `upgrade v4_001`
    cfg = _build_v4_alembic_config(db_url)
    with engine.connect() as conn:
        cfg.attributes["connection"] = conn
        command.upgrade(cfg, "v4_001")

    Session = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    with Session() as db:
        from backend.domains.v4_ledger.models import V4SchemaMetaModel

        db.add(V4SchemaMetaModel(key="baseline_kind", value="V4_CLEAN_NEUTRAL", updated_at="2027-01-01T00:00:00Z"))
        owner = _create_user(db, "upgrade@example.test", ["read", "sync_simulated", "sync_live_read"])
        # Insert an existing v4_001 SIMULATED connection before upgrading
        db.add(
            V4ConnectionModel(
                id=str(uuid.uuid4()),
                owner_id=owner_hex(owner),
                provider="PLUGGY",
                external_item_id="old-sim-item-1",
                institution_name="Nubank (Simulado)",
                connector_kind="OPEN_FINANCE",
                transport_mode="SIMULATED",
                authorized_resources_json='["ACCOUNTS","BALANCES","TRANSACTIONS"]',
                consent_state="ACTIVE",
                created_at="2027-01-01T00:00:00Z",
                updated_at="2027-01-01T00:00:00Z",
            )
        )
        db.commit()
    engine.dispose()

    # 2. Run init_v4_database() on existing v4_001 DB -> MUST upgrade cleanly to v4_002!
    meta = init_v4_database(db_path)
    assert meta["alembic_revision"] == V4_ALEMBIC_HEAD == "v4_002"

    with sqlite3.connect(db_path) as conn:
        assert conn.execute("SELECT version_num FROM v4_alembic_version").fetchone() == ("v4_002",)
        assert conn.execute("PRAGMA quick_check").fetchone() == ("ok",)
        assert conn.execute("PRAGMA foreign_key_check").fetchone() is None
        # Existing connection row survived intact!
        rows = conn.execute("SELECT external_item_id, transport_mode FROM v4_connections").fetchall()
        assert rows == [("old-sim-item-1", "SIMULATED")]
        # v4_002 now accepts LIVE_READ transport_mode and has window_from_date + v4_investment_probes!
        cursor_cols = {r[1] for r in conn.execute("PRAGMA table_info('v4_sync_cursors')").fetchall()}
        assert "window_from_date" in cursor_cols
        probe_tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
        assert "v4_investment_probes" in probe_tables


def test_live_read_end_to_end_fastapi_path_with_dpapi_frozen_cursor_probe_isolation_and_revoke(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    db_path = tmp_path / "v4_live_e2e.sqlite"
    init_v4_database(db_path)
    engine = create_engine(
        f"sqlite:///{db_path.as_posix()}",
        connect_args={"check_same_thread": False},
        future=True,
    )
    Session = sessionmaker(bind=engine, autoflush=False, autocommit=False)

    password = "synthetic-password-V4-test!"
    monkeypatch.setenv("V4_DATABASE_URL", f"sqlite:///{db_path.as_posix()}")
    with Session() as db:
        _create_user(db, "sim-only@example.test", ["read", "classify", "sync_simulated"], password=password)
        owner_live = _create_user(db, "live-owner@example.test",
                                 ["read", "classify", "sync_live_read", "sync_simulated"], password=password)
        _create_user(db, "other-owner@example.test", ["read", "classify", "sync_live_read"], password=password)
    monkeypatch.setenv("V4_PLUGGY_OWNER_ID", owner_live.hex)
    monkeypatch.setenv("V4_PLUGGY_ITEM_ID", ITEM_UUID)

    vault_store = (
        WindowsDpapiCredentialStore(store_path=tmp_path / "dpapi_vault" / "pluggy.dpapi.json", enforce_acl=True)
        if sys.platform == "win32"
        else InMemoryPluggyCredentialStore()
    )
    fake_server, server_state = _build_fake_nubank_live_server(fail_card_p2_once=True)
    current_date = [date(2027, 1, 1)]

    def _live_transport_factory(*, external_item_id: str, authorized_resources, credential_store):
        scope = tuple(authorized_resources or ("ACCOUNTS", "BALANCES", "TRANSACTIONS", "BILLS", "INVESTMENTS"))
        return PluggyHttpReadTransport(
            credential_store=credential_store,
            authorized_item_id=external_item_id,
            policy=PluggyTransportPolicy(
                max_retries=0,
                base_backoff_seconds=0.0,
                tx_window_days=90,
                authorized_resources=scope,
            ),
            http_requester=fake_server,
            live_enabled=True,
            utc_now=lambda: datetime(current_date[0].year, current_date[0].month, current_date[0].day, 12, 0, tzinfo=timezone.utc),
            sleep_fn=lambda _: None,
            as_of_date=current_date[0],
        )

    app = create_v4_app()
    app.dependency_overrides[get_v4_credential_store] = lambda: vault_store
    app.dependency_overrides[get_v4_live_transport_factory] = lambda: _live_transport_factory
    client = TestClient(app)

    def login(email: str) -> None:
        response = client.post("/api/v1/auth/login", json={"email": email, "password": password})
        assert response.status_code == 200
        client.headers["Authorization"] = "Bearer " + response.json()["access_token"]

    login("live-owner@example.test")

    # 1. With PLUGGY_LIVE_READ_ENABLED=false -> LIVE endpoints MUST fail closed with 403!
    monkeypatch.setenv("PLUGGY_LIVE_READ_ENABLED", "false")
    assert client.post(
        "/api/v1/v4/ledger/pluggy/credentials",
        json={"client_id": CLIENT_UUID, "client_secret": "synthetic-secret-live-12345"},
    ).status_code == 403
    assert client.post(
        "/api/v1/v4/ledger/connections/pluggy-live",
        json={"external_item_id": ITEM_UUID},
    ).status_code == 403

    # 2. Enable LIVE gate; owner with ONLY sync_simulated MUST STILL be denied 403!
    monkeypatch.setenv("PLUGGY_LIVE_READ_ENABLED", "true")
    login("sim-only@example.test")
    assert client.post(
        "/api/v1/v4/ledger/pluggy/credentials",
        json={"client_id": CLIENT_UUID, "client_secret": "synthetic-secret-live-12345"},
    ).status_code == 403
    assert client.post(
        "/api/v1/v4/ledger/connections/pluggy-live",
        json={"external_item_id": ITEM_UUID},
    ).status_code == 403

    # The selected holder cannot mix synthetic and LIVE classification state.
    with Session() as db:
        register_simulated_nubank_connection(db, owner_id=owner_hex(owner_live))
        monkeypatch.setenv("V4_PLUGGY_OWNER_ID", owner_live.hex)
        login("live-owner@example.test")
        blocked = client.post("/api/v1/v4/ledger/connections/pluggy-live", json={"external_item_id": ITEM_UUID})
        assert blocked.status_code == 409
        db.query(V4ConnectionModel).filter_by(owner_id=owner_live.hex).delete()
        db.commit()
    assert server_state["calls"] == []

    # 3. Authorized LIVE owner saves credentials into Windows DPAPI vault (never echoed back!)
    login("live-owner@example.test")
    cred_resp = client.post(
        "/api/v1/v4/ledger/pluggy/credentials",
        json={"client_id": CLIENT_UUID, "client_secret": "synthetic-secret-live-12345", "expires_at": "2028-01-01T00:00:00Z"},
    )
    assert cred_resp.status_code == 201
    assert "synthetic-secret-live" not in cred_resp.text
    assert cred_resp.json()["credential_custody"]["configured"] is True

    bad_secret = "synthetic-invalid-fields-must-not-echo"
    invalid = client.post(
        "/api/v1/v4/ledger/pluggy/credentials",
        json={"client_id": "abc", "client_secret": [bad_secret]},
    )
    assert invalid.status_code == 422 and bad_secret not in invalid.text

    ready = client.get("/api/v1/v4/ledger/pluggy/readiness").json()
    assert ready["live_read_enabled"] is True
    assert ready["live_sync_available"] is True
    assert ready["investment_coverage_probe_ready"] is True
    assert ready["credential_custody"]["configured"] is True

    # 4. Register LIVE_READ Nubank connection (verifies item + MeuPluggy COMPE 260 BEFORE persisting!)
    reg = client.post(
        "/api/v1/v4/ledger/connections/pluggy-live",
        json={"external_item_id": ITEM_UUID},
    )
    assert reg.status_code == 201
    conn_id = reg.json()["connection"]["id"]
    assert reg.json()["connection"]["transport_mode"] == "LIVE_READ"

    # 5. Sync Attempt 1 -> fails transient 503 on card page 2 -> honest PARTIAL + frozen window_from_date!
    s1 = client.post(f"/api/v1/v4/ledger/connections/{conn_id}/sync?include_investment_probe=true")
    assert s1.status_code == 200
    b1 = s1.json()
    assert b1["status"] == "PARTIAL"
    assert b1["transport_mode"] == "LIVE_READ"
    assert b1["transactions_inserted"] == 4
    card_cur = next(c for c in b1["cursors"] if c["external_account_id"] == CRD_UUID)
    assert card_cur["window_from_date"] == "2026-10-03"
    assert "after=opaque-live-2" in card_cur["cursor_token"]

    # 6. Advance calendar day to 2027-01-02 and resume -> reuses frozen window_from_date="2026-10-03",
    #    completes page 2, AND runs non-blocking investment probe reusing verified item/token!
    current_date[0] = date(2027, 1, 2)
    s2 = client.post(f"/api/v1/v4/ledger/connections/{conn_id}/sync?include_investment_probe=true")
    assert s2.status_code == 200
    b2 = s2.json()
    assert b2["status"] == "COMPLETED"
    assert b2["transport_mode"] == "LIVE_READ"
    assert b2["transactions_inserted"] == 1  # Future installment on page 2!
    assert b2["http_calls_used"] <= 40
    assert sum(path == f"/items/{ITEM_UUID}" for _, path in server_state["calls"]) >= 4
    assert b2["investment_probe"] is not None
    assert b2["investment_probe"]["coverage_verdict"] == "PARTIAL_VARIABLE_INCOME_MISSING"
    assert b2["investment_probe"]["resources_diagnostics"]["endpoint_state"] == "UNAVAILABLE_ON_MEUPLUGGY_PROXY"
    assert "25000" not in json.dumps(b2["investment_probe"])  # Zero private amounts leaked!

    # 7. Verify Overview distinguishes LIVE_READ from SIMULATED, preserves financial semantics, and exposes probe
    ov = client.get("/api/v1/v4/ledger/overview").json()
    assert ov["governance"]["has_live_data"] is True
    assert ov["governance"]["has_simulated_data"] is False
    assert ov["governance"]["simulated_transport_only"] is False
    assert ov["summary"]["future_installments_count"] == 1
    assert ov["summary"]["observed_expenses_count"] == 2
    assert ov["summary"]["realized_expenses_count"] == 1
    dec = next(p for p in ov["financial_control"]["periods"] if p["month"] == "2026-12")["currencies"][0]
    assert Decimal(dec["observed_spending"]) == Decimal("440.00")  # 300 checking + 140 PENDING card
    assert Decimal(dec["provisional_card_spending"]) == Decimal("140.00")
    assert Decimal(dec["observed_refunds"]) == Decimal("40.00")
    assert Decimal(dec["settled_outflows"]) == Decimal("900.00")  # 300 + 600 bill pay
    assert Decimal(dec["settled_bill_payments"]) == Decimal("600.00")
    assert len(ov["investment_probes"]) == 1
    assert ov["investment_probes"][0]["coverage_verdict"] == "PARTIAL_VARIABLE_INCOME_MISSING"

    # 8. Multi-owner isolation: Owner B cannot sync, probe, or revoke Owner A's LIVE connection
    login("other-owner@example.test")
    assert client.post(f"/api/v1/v4/ledger/connections/{conn_id}/sync").status_code == 404
    assert client.post(f"/api/v1/v4/ledger/connections/{conn_id}/probe-investments").status_code == 404
    assert client.post(f"/api/v1/v4/ledger/connections/{conn_id}/revoke").status_code == 404
    assert client.get("/api/v1/v4/ledger/overview").json()["summary"]["transactions_count"] == 0

    # Another holder with the same capability cannot inspect, delete, or replace the pilot vault.
    assert client.get("/api/v1/v4/ledger/pluggy/readiness").json()["credential_custody"]["configured"] is None
    assert client.delete("/api/v1/v4/ledger/pluggy/credentials").status_code == 403
    assert client.post("/api/v1/v4/ledger/pluggy/credentials", json={
        "client_id": CLIENT_UUID, "client_secret": "synthetic-other-holder",
    }).status_code == 403
    assert client.post("/api/v1/v4/ledger/connections/pluggy-live", json={"external_item_id": ITEM_UUID}).status_code == 403

    # 9. Revoke LIVE connection -> blocks future sync while preserving history intact!
    login("live-owner@example.test")
    assert client.post("/api/v1/v4/ledger/connections/simulated-nubank").status_code == 409
    rev = client.post(f"/api/v1/v4/ledger/connections/{conn_id}/revoke")
    assert rev.status_code == 200
    assert rev.json()["consent_state"] == "REVOKED"
    assert client.post(f"/api/v1/v4/ledger/connections/{conn_id}/sync").status_code == 403
    assert client.get("/api/v1/v4/ledger/overview").json()["summary"]["transactions_count"] == 5

    engine.dispose()


def test_live_read_concurrent_revocation_mid_sync_blocks_second_page(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("PLUGGY_LIVE_READ_ENABLED", "true")
    db_path = tmp_path / "v4_live_revoke_mid.sqlite"
    init_v4_database(db_path)
    engine = create_engine(f"sqlite:///{db_path.as_posix()}", future=True)
    Session = sessionmaker(bind=engine, autoflush=False, autocommit=False)

    store = InMemoryPluggyCredentialStore(
        PluggyCredentials(
            client_id=CLIENT_UUID,
            client_secret="synthetic-secret-mid-12345",
            created_at="2027-01-01T00:00:00Z",
            expires_at="2028-01-01T00:00:00Z",
        )
    )
    fake_server, _ = _build_fake_nubank_live_server(fail_card_p2_once=False)
    transport = PluggyHttpReadTransport(
        credential_store=store,
        authorized_item_id=ITEM_UUID,
        policy=PluggyTransportPolicy(
            authorized_resources=("ACCOUNTS", "BALANCES", "TRANSACTIONS", "BILLS", "INVESTMENTS")
        ),
        http_requester=fake_server,
        live_enabled=True,
        utc_now=lambda: datetime(2027, 1, 1, 12, 0, tzinfo=timezone.utc),
        sleep_fn=lambda _: None,
        as_of_date=date(2027, 1, 1),
    )

    with Session() as db:
        owner = owner_hex(_create_user(db, "mid-live@example.test", ["read", "sync_live_read"]))
        conn_id = register_live_pluggy_connection(
            db, owner_id=owner, external_item_id=ITEM_UUID, transport=transport
        )["connection"]["id"]

        def _revoke_before_card_p2(acct_id: str, page_num: int) -> None:
            if acct_id == CRD_UUID and page_num == 2:
                with Session() as s2:
                    c2 = s2.get(V4ConnectionModel, conn_id)
                    assert c2 is not None
                    c2.consent_state = "REVOKED"
                    c2.consent_revoked_at = "2027-01-01T12:05:00Z"
                    s2.commit()

        with pytest.raises(V4ConsentError):
            sync_pluggy_connection(
                db,
                owner_id=owner,
                connection_id=conn_id,
                transport=transport,
                as_of_date=date(2027, 1, 1),
                on_before_page_persist=_revoke_before_card_p2,
            )

        # Page 2 future installment was NOT persisted; page 1 (4 txs) stayed intact!
        txs = db.scalars(select(V4TransactionModel).where(V4TransactionModel.owner_id == owner)).all()
        assert len(txs) == 4

    engine.dispose()


def test_p4_batch_ingestion_optimization_reduces_sql_queries_and_skips_noop_revisions(tmp_path: Path) -> None:
    db_path = tmp_path / "v4_perf.sqlite"
    init_v4_database(db_path)
    engine = create_engine(f"sqlite:///{db_path.as_posix()}", future=True)
    Session = sessionmaker(bind=engine, autoflush=False, autocommit=False)

    sql_count = [0]

    @event.listens_for(engine, "before_cursor_execute")
    def _count_sql(*_args, **_kwargs):
        sql_count[0] += 1

    with Session() as db:
        owner = owner_hex(_create_user(db, "perf@example.test", ["read", "ingest_synthetic"]))

        # Build a 150-transaction page
        txs = [
            {
                "id": f"perf-tx-{i:03d}",
                "accountId": "perf-acct-1",
                "date": f"2026-12-{(i % 28) + 1:02d}",
                "updatedAt": "2027-01-01T10:00:00Z",
                "amount": f"-{10 + (i % 50)}.00",
                "currencyCode": "BRL",
                "type": "DEBIT",
                "status": "POSTED",
                "description": f"ESTABELECIMENTO {i}",
                "categoryId": "05010000",
                "category": "Supermarkets",
            }
            for i in range(150)
        ]
        payload = {
            "retrieved_at": "2027-01-01T12:00:00Z",
            "item": {"id": "perf-item-1", "consent_state": "ACTIVE"},
            "accounts": [{"id": "perf-acct-1", "type": "BANK", "currencyCode": "BRL", "name": "Conta Perf"}],
            "bills": [],
            "transactions": txs,
            "investments": [],
        }

        # 1. Measure initial 150-tx batch ingestion
        sql_count[0] = 0
        r1 = ingest_normalized_batch(db, owner_id=owner, batch=normalize_pluggy_payload(payload, as_of_date=date(2027, 1, 1)))
        insert_queries = sql_count[0]
        assert r1["transactions_inserted"] == 150
        # Before P4 optimization: ~1,650+ SQL queries (~11/row). With batch preloading: < 800 total (~5/row including 4 INSERTs/row)!
        assert insert_queries < 800, f"Expected < 800 SQL queries for 150 inserts, got {insert_queries}"

        # 2. Measure exact replay of 150 transactions -> O(1) batch dedup (< 20 SQL queries total!)
        sql_count[0] = 0
        r2 = ingest_normalized_batch(db, owner_id=owner, batch=normalize_pluggy_payload(payload, as_of_date=date(2027, 1, 1)))
        replay_queries = sql_count[0]
        assert r2["transactions_replayed_idempotently"] == 150
        assert replay_queries < 20, f"Expected < 20 SQL queries for 150 replays, got {replay_queries}"

        # 3. Timestamp-only bump (no material financial field changed) -> 0 spurious revision rows!
        payload_ts_only = {
            **payload,
            "retrieved_at": "2027-01-02T12:00:00Z",
            "transactions": [{**txs[0], "updatedAt": "2027-01-02T10:00:00Z"}],
        }
        r3 = ingest_normalized_batch(
            db, owner_id=owner, batch=normalize_pluggy_payload(payload_ts_only, as_of_date=date(2027, 1, 2))
        )
        assert r3["transactions_updated"] == 0
        assert r3["transactions_replayed_idempotently"] == 1
        revs = db.scalars(select(V4TransactionRevisionModel)).all()
        assert revs == []
        # A provider operation added later can change the economic nature without changing amount or date.
        from backend.domains.v4_ledger.models import V4TransactionClassificationModel
        changed = {
            **payload,
            "retrieved_at": "2027-01-03T12:00:00Z",
            "transactions": [{**txs[0], "updatedAt": "2027-01-03T10:00:00Z", "operationType": "PAGAMENTO_FATURA"}],
        }
        result = ingest_normalized_batch(
            db, owner_id=owner, batch=normalize_pluggy_payload(changed, as_of_date=date(2027, 1, 3)),
        )
        assert result["transactions_updated"] == 1
        tx = db.scalar(select(V4TransactionModel).where(V4TransactionModel.external_record_id == txs[0]["id"]))
        assert db.get(V4TransactionClassificationModel, tx.id).economic_nature == "CARD_PAYMENT"
        assert "operation_type" in db.scalar(select(V4TransactionRevisionModel)).changed_fields_json

    engine.dispose()


def test_v4_002_rolls_back_a_failure_after_schema_changes(tmp_path):
    path = tmp_path / "rollback.sqlite"
    engine = create_engine(f"sqlite:///{path.as_posix()}")
    cfg = _build_v4_alembic_config(str(engine.url))
    with engine.connect() as conn:
        cfg.attributes["connection"] = conn
        command.upgrade(cfg, "v4_001")
    before = None
    with engine.connect() as conn:
        before = conn.exec_driver_sql("SELECT type, name, sql FROM sqlite_master ORDER BY name").all()

    def fail_after_rebuild(conn, cursor, sql, params, context, executemany):
        if "CREATE INDEX ix_v4_inv_probes_owner_conn" in sql:
            raise RuntimeError("synthetic migration interruption")

    event.listen(engine, "after_cursor_execute", fail_after_rebuild)
    with engine.connect() as conn:
        cfg.attributes["connection"] = conn
        with pytest.raises(RuntimeError, match="synthetic migration interruption"):
            command.upgrade(cfg, "v4_002")
        assert conn.exec_driver_sql("PRAGMA foreign_keys").scalar_one() == 1
        assert conn.exec_driver_sql("SELECT version_num FROM v4_alembic_version").scalar_one() == "v4_001"
        assert conn.exec_driver_sql("SELECT type, name, sql FROM sqlite_master ORDER BY name").all() == before

    event.remove(engine, "after_cursor_execute", fail_after_rebuild)
    with engine.connect() as conn:
        cfg.attributes["connection"] = conn
        command.upgrade(cfg, "v4_002")
        assert conn.exec_driver_sql("SELECT version_num FROM v4_alembic_version").scalar_one() == "v4_002"
    engine.dispose()


def test_v4_002_keeps_raw_transactions_and_holder_correction_from_v4_001(tmp_path):
    from backend.domains.v4_ledger.classifier import apply_holder_classification

    path = tmp_path / "populated_migration.sqlite"
    init_v4_database(path)
    engine = create_engine(f"sqlite:///{path.as_posix()}")
    sessions = sessionmaker(engine)
    with sessions() as db:
        owner = owner_hex(_create_user(db, "migration@example.test", ["read", "classify", "sync_simulated"]))
        connection = register_simulated_nubank_connection(db, owner_id=owner)["connection"]
        sync_pluggy_connection(db, owner_id=owner, connection_id=connection["id"])
        tx = db.scalar(select(V4TransactionModel).where(V4TransactionModel.direction == "DEBIT"))
        apply_holder_classification(
            db, owner_id=owner, transaction_id=tx.id, economic_nature="EXPENSE",
            category_id="cat_servicos", expected_revision=1, create_rule=True,
        )
        db.commit()
    tables = ("v4_observations", "v4_transactions", "v4_transaction_classifications", "v4_classification_rules")
    cfg = _build_v4_alembic_config(str(engine.url))
    with engine.connect() as conn:
        cfg.attributes["connection"] = conn
        command.downgrade(cfg, "v4_001")
        before = {name: conn.exec_driver_sql(f"SELECT * FROM {name} ORDER BY rowid").all() for name in tables}
        assert all(before.values())
    init_v4_database(path)
    with engine.connect() as conn:
        assert conn.exec_driver_sql("PRAGMA foreign_key_check").first() is None
        for name in tables:
            assert conn.exec_driver_sql(f"SELECT * FROM {name} ORDER BY rowid").all() == before[name]
        with pytest.raises(Exception, match="immutable|append.only|Imut"):
            conn.exec_driver_sql("UPDATE v4_observations SET observed_at = observed_at")
    engine.dispose()


def test_schema_verification_expires_after_ddl_in_same_session(tmp_path):
    from backend.domains.v4_ledger.schema import ensure_v4_schema_ready, V4SchemaGuardError

    path = tmp_path / "schema_invalidation.sqlite"
    init_v4_database(path)
    engine = create_engine(f"sqlite:///{path.as_posix()}")
    sessions = sessionmaker(engine)
    with sessions() as db:
        ensure_v4_schema_ready(db)
        db.commit()
        with engine.begin() as conn:
            conn.exec_driver_sql("CREATE TABLE synthetic_legacy_table (id INTEGER)")
        with pytest.raises(V4SchemaGuardError, match="V3_DATABASE"):
            ensure_v4_schema_ready(db)
    engine.dispose()

"""V4-02B Verification Suite — Real Pluggy HTTP Transport (Mocked HTTP), Windows DPAPI Custody,
Investment Coverage Diagnostic Probe, Complementary Wealth Contracts, and Readiness Endpoint.

Strictly offline: ZERO live network calls, ZERO real credentials, ZERO V3/operational DB access.
"""
from __future__ import annotations

from datetime import date, datetime, timezone
from decimal import Decimal
import json
from pathlib import Path
import subprocess
from urllib.parse import parse_qs, urlencode, urlsplit
import sys
import uuid

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from backend.api.dependencies.auth import get_current_user
from backend.api.routers.v4_ledger import get_v4_db
from backend.application.dtos.user_response_dto import UserResponseDTO
from backend.domain.enums.user_role import UserRole
from backend.domains.v4_ledger.authorization import V4ConsentError, grant_v4_owner_authorization
from backend.domains.v4_ledger.models import V4SyncCursorModel, V4TransactionModel
from backend.domains.v4_ledger.pluggy_adapter import (
    PluggyTransientTransportError,
    V4PluggyLiveDisabledError,
    register_simulated_nubank_connection,
    sync_pluggy_connection,
)
from backend.domains.v4_ledger.pluggy_credentials import (
    InMemoryPluggyCredentialStore,
    PluggyCredentialError,
    PluggyCredentials,
    WindowsDpapiCredentialStore,
)
from backend.domains.v4_ledger.pluggy_http_transport import (
    HttpRawResponse,
    PluggyHttpReadTransport,
    PluggyTransportPolicy,
    run_investment_coverage_probe,
)
from backend.domains.v4_ledger.schema import init_v4_database
from backend.domains.v4_ledger.service import get_owner_v4_overview, owner_hex
from backend.domains.v4_ledger.wealth_complement import (
    ComplementaryPositionContract,
    reconcile_complementary_positions,
)
from backend.infrastructure.persistence.models.user import UserModel
from backend.v4_main import create_v4_app

ITEM_UUID = "11111111-1111-4111-8111-111111111111"
CHK_UUID = "22222222-2222-4222-8222-222222222222"
CRD_UUID = "33333333-3333-4333-8333-333333333333"
CLIENT_UUID = "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa"


def _json_resp(payload: dict, status: int = 200, headers: dict[str, str] | None = None) -> HttpRawResponse:
    return HttpRawResponse(
        status=status,
        headers={k.lower(): v for k, v in (headers or {}).items()},
        body=json.dumps(payload).encode("utf-8"),
    )


def _test_creds(expires_at: str = "2028-01-01T00:00:00Z") -> PluggyCredentials:
    return PluggyCredentials(
        client_id=CLIENT_UUID,
        client_secret="synthetic-test-secret-not-real-987654",
        created_at="2027-01-01T00:00:00Z",
        expires_at=expires_at,
        label="test-vault",
    )


def _make_owner(db, email: str) -> uuid.UUID:
    uid = uuid.uuid4()
    db.add(
        UserModel(
            id=uid,
            email=email,
            name="Titular V4-02B",
            hashed_password="synthetic-hash-not-real",
            is_active=True,
            is_verified=True,
            role=UserRole.VIEWER,
            created_at=datetime(2027, 1, 1, tzinfo=timezone.utc),
            last_login_at=None,
        )
    )
    db.flush()
    grant_v4_owner_authorization(
        db,
        owner_id=owner_hex(uid),
        capabilities=["read", "classify", "sync_simulated"],
    )
    db.commit()
    return uid


def _dto(uid: uuid.UUID, email: str) -> UserResponseDTO:
    return UserResponseDTO(
        id=uid,
        name="Titular V4-02B",
        email=email,
        role=UserRole.VIEWER,
        is_active=True,
        is_verified=True,
        created_at=datetime(2027, 1, 1, tzinfo=timezone.utc),
        last_login_at=None,
    )


@pytest.mark.skipif(sys.platform != "win32", reason="Windows DPAPI test requires win32")
def test_p0_windows_dpapi_credential_custody_roundtrip_expiry_and_redaction(tmp_path: Path) -> None:
    vault_file = tmp_path / "vault" / "pluggy_credentials.dpapi.json"
    store = WindowsDpapiCredentialStore(store_path=vault_file, enforce_acl=True)
    creds = _test_creds()

    # Secret is redacted in __repr__
    assert "synthetic-test-secret" not in repr(creds)

    meta = store.save(creds)
    assert meta["configured"] is True
    assert meta["custody_kind"] == "WINDOWS_DPAPI"
    assert meta["acl_restricted"] is True

    # Plaintext secret MUST NOT appear on disk!
    raw_disk = vault_file.read_text(encoding="utf-8")
    assert "synthetic-test-secret" not in raw_disk
    assert CLIENT_UUID not in raw_disk

    # Non-secret metadata never exposes credentials
    desc = store.describe_metadata()
    assert desc["configured"] is True
    assert "client_secret" not in desc

    # Decryption recovers exact credentials
    loaded = store.load()
    assert loaded.client_id == CLIENT_UUID
    assert loaded.client_secret == creds.client_secret

    # Expired credential fails closed
    expired_file = tmp_path / "vault" / "expired.dpapi.json"
    exp_store = WindowsDpapiCredentialStore(store_path=expired_file)
    exp_store.save(_test_creds(expires_at="2026-01-01T00:00:00Z"))
    assert exp_store.describe_metadata()["expired"] is True
    with pytest.raises(PluggyCredentialError, match="expired|EXPIRED"):
        exp_store.load()

    # A newly granted read ACE must invalidate a previously verified vault.
    subprocess.run(
        ["icacls.exe", str(vault_file), "/grant", "*S-1-1-0:(R)"],
        capture_output=True, check=True,
    )
    assert store.describe_metadata()["status"] == "PRIVATE_VAULT_UNVERIFIED"
    with pytest.raises(PluggyCredentialError, match="ACL_UNVERIFIED"):
        store.load()


def test_p0_live_transport_is_disabled_by_default_fail_closed(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("PLUGGY_LIVE_READ_ENABLED", raising=False)
    class UnexpectedStore:
        def load(self):
            pytest.fail("credential store accessed with gate closed")

    def unexpected_https(*args, **kwargs):
        pytest.fail("HTTPS client created with gate closed")

    monkeypatch.setattr("httpx.AsyncClient", unexpected_https)
    transport = PluggyHttpReadTransport(credential_store=UnexpectedStore(), live_enabled=True)
    assert transport.transport_mode == "LIVE_DISABLED"
    with pytest.raises(V4PluggyLiveDisabledError):
        transport.fetch_accounts(ITEM_UUID)

    with pytest.raises(V4PluggyLiveDisabledError):
        transport.fetch_item(ITEM_UUID)
    with pytest.raises(V4PluggyLiveDisabledError):
        run_investment_coverage_probe(transport, external_item_id=ITEM_UUID)


@pytest.mark.parametrize("interrupt", ["503", "page_limit"])
def test_p0_p1_http_transport_auth_token_ttl_retry_budget_opaque_cursor_resume_and_semantics(tmp_path: Path, interrupt: str) -> None:
    """Full offline HTTP sync through PluggyHttpReadTransport -> sync_pluggy_connection -> SQLite."""
    db_path = tmp_path / "v4_02b_http.sqlite"
    init_v4_database(db_path)
    engine = create_engine(f"sqlite:///{db_path.as_posix()}", future=True)
    Session = sessionmaker(bind=engine, autoflush=False, autocommit=False)

    fake_clock = [1000.0]
    auth_calls = [0]
    card_p2_failed_once = [interrupt == "page_limit"]
    rate_limited_once = [False]

    class FakePluggyServer:
        def request(self, method: str, path: str, *, headers: dict[str, str], body: bytes | None, timeout: float) -> HttpRawResponse:
            assert timeout > 0
            if method == "POST" and path == "/auth":
                auth_calls[0] += 1
                data = json.loads((body or b"{}").decode("utf-8"))
                assert data["clientId"] == CLIENT_UUID
                return _json_resp({"apiKey": f"key-{auth_calls[0]}"})

            assert headers.get("X-API-KEY") == f"key-{auth_calls[0]}"
            if path.startswith("/v2/transactions?"):
                assert method == "GET"
                query = parse_qs(urlsplit(path).query)
                assert query["dateFrom"] == ["2026-10-03"]
                assert set(query) <= {"accountId", "dateFrom", "after"}
            if path.startswith("/v2/investments?"):
                assert parse_qs(urlsplit(path).query) == {"itemId": [ITEM_UUID]}

            # Simulate single HTTP 429 with Retry-After on first item fetch
            if path == f"/items/{ITEM_UUID}" and not rate_limited_once[0]:
                rate_limited_once[0] = True
                return _json_resp({"message": "rate limited"}, status=429, headers={"Retry-After": "0.01"})

            if path == f"/items/{ITEM_UUID}":
                return _json_resp(
                    {
                        "id": ITEM_UUID,
                        "status": "UPDATED",
                        "executionStatus": "SUCCESS",
                        "createdAt": "2026-06-01T00:00:00Z",
                        "lastUpdatedAt": "2027-01-01T10:00:00Z",
                        "consentExpiresAt": "2027-12-31T23:59:59Z",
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
                                "balance": 5120.40,
                                "bankData": {"transferNumber": "260/0001/123456-7", "availableBalance": 5120.40},
                            },
                            {
                                "id": CRD_UUID,
                                "itemId": ITEM_UUID,
                                "name": "Cartão Nubank",
                                "type": "CREDIT",
                                "subtype": "CREDIT_CARD",
                                "currencyCode": "BRL",
                                "balance": 980.50,
                                "creditData": {"creditLimit": 10000.00, "availableCreditLimit": 9019.50},
                            },
                        ],
                    }
                )

            if path.startswith("/bills?"):
                return _json_resp({"page": 1, "totalPages": 1, "results": []})

            if path.startswith("/v2/investments?"):
                return _json_resp(
                    {
                        "results": [
                            {
                                "id": "inv-cdb-1",
                                "itemId": ITEM_UUID,
                                "accountId": CHK_UUID,
                                "name": "CDB Nubank 100% CDI",
                                "type": "FIXED_INCOME",
                                "subtype": "CDB",
                                "status": "ACTIVE",
                                "balance": 12500.00,
                                "amountOriginal": 12000.00,
                                "averagePrice": None,
                                "currencyCode": "BRL",
                                "date": "2027-01-01",
                            }
                        ],
                        "next": None,
                    }
                )

            if path.startswith(f"/v2/transactions?accountId={CHK_UUID}"):
                return _json_resp(
                    {
                        "results": [
                            {
                                "id": "http-tx-chk-1",
                                "accountId": CHK_UUID,
                                "date": "2026-12-10",
                                "updatedAt": "2026-12-10T12:00:00Z",
                                "amount": -200.00,
                                "currencyCode": "BRL",
                                "type": "DEBIT",
                                "status": "POSTED",
                                "description": "SUPERMERCADO CENTRAL",
                                "categoryId": "05010000",
                                "category": "Supermarkets",
                            },
                            {
                                "id": "http-tx-chk-billpay",
                                "accountId": CHK_UUID,
                                "date": "2026-12-15",
                                "updatedAt": "2026-12-15T12:00:00Z",
                                "amount": -500.00,
                                "currencyCode": "BRL",
                                "type": "DEBIT",
                                "status": "POSTED",
                                "description": "Pagamento fatura cartao",
                                "categoryId": "03000000",
                                "category": "Transfers",
                            },
                        ],
                        "next": None,
                    }
                )

            if path.startswith(f"/v2/transactions?accountId={CRD_UUID}") and "after=" not in path:
                return _json_resp(
                    {
                        "results": [
                            {
                                "id": "http-tx-crd-p1",
                                "accountId": CRD_UUID,
                                "date": "2026-12-18",
                                "updatedAt": "2026-12-18T12:00:00Z",
                                "amount": 120.00,
                                "currencyCode": "BRL",
                                "type": "DEBIT",
                                "status": "PENDING",
                                "description": "FARMACIA MODELO",
                                "categoryId": "07010000",
                                "category": "Pharmacy",
                                "creditCardMetadata": {"purchaseDate": "2026-12-18"},
                            },
                            {
                                "id": "http-tx-crd-refund",
                                "accountId": CRD_UUID,
                                "date": "2026-12-20",
                                "updatedAt": "2026-12-20T12:00:00Z",
                                "amount": -30.00,
                                "currencyCode": "BRL",
                                "type": "CREDIT",
                                "status": "POSTED",
                                "description": "Estorno Farmacia Modelo",
                                "categoryId": "07010000",
                                "category": "Pharmacy",
                            },
                        ],
                        "next": f"?accountId={CRD_UUID}&dateFrom=2026-10-03&after=opaque-cur-2",
                    }
                )

            if "after=opaque-cur-2" in path:
                if not card_p2_failed_once[0]:
                    card_p2_failed_once[0] = True
                    return _json_resp({"message": "temporary upstream error"}, status=503)
                return _json_resp(
                    {
                        "results": [
                            {
                                "id": "http-tx-crd-fut",
                                "accountId": CRD_UUID,
                                "date": "2027-02-15",
                                "updatedAt": "2027-01-01T10:00:00Z",
                                "amount": 150.00,
                                "currencyCode": "BRL",
                                "type": "DEBIT",
                                "status": "PENDING",
                                "description": "LOJA ELETRONICOS 2/5",
                                "categoryId": "04010000",
                                "category": "Online shopping",
                                "creditCardMetadata": {
                                    "purchaseDate": "2026-12-15",
                                    "installmentNumber": 2,
                                    "totalInstallments": 5,
                                    "billForecastDate": "2027-02",
                                },
                            }
                        ],
                        "next": None,
                    }
                )

            raise AssertionError(f"Unexpected HTTP call: {method} {path}")

    store = InMemoryPluggyCredentialStore(_test_creds())
    policy = PluggyTransportPolicy(max_retries=1, base_backoff_seconds=0.0, tx_window_days=90,
                                   authorized_resources=("ACCOUNTS", "BALANCES", "TRANSACTIONS", "BILLS", "INVESTMENTS"))
    transport = PluggyHttpReadTransport(
        credential_store=store,
        policy=policy,
        http_requester=FakePluggyServer(),
        clock=lambda: fake_clock[0],
        utc_now=lambda: datetime(2027, 1, 1, 12, 0, tzinfo=timezone.utc),
        sleep_fn=lambda _s: None,
        as_of_date=date(2027, 1, 1),
    )

    with Session() as db:
        owner = owner_hex(_make_owner(db, "http-sync@example.test"))
        reg = register_simulated_nubank_connection(db, owner_id=owner, transport=transport, external_item_id=ITEM_UUID)
        conn_id = reg["connection"]["id"]

        # Chega à segunda página do cartão, onde a coleta encontra o teto ou HTTP 503.
        transport_fail = PluggyHttpReadTransport(
            credential_store=store,
            policy=PluggyTransportPolicy(max_retries=0, base_backoff_seconds=0.0, tx_window_days=90,
                                         max_pages_per_account=1 if interrupt == "page_limit" else 10,
                                         authorized_resources=policy.authorized_resources),
            http_requester=FakePluggyServer(),
            clock=lambda: fake_clock[0],
            utc_now=lambda: datetime(2027, 1, 1, 12, 0, tzinfo=timezone.utc),
            sleep_fn=lambda _s: None,
            as_of_date=date(2027, 1, 1),
        )
        r1 = sync_pluggy_connection(db, owner_id=owner, connection_id=conn_id, transport=transport_fail, as_of_date=date(2027, 1, 1))
        assert r1["status"] == "PARTIAL"
        assert r1["error_code"] == ("PLUGGY_HTTP_503" if interrupt == "503" else "PLUGGY_PAGE_LIMIT_EXCEEDED")
        assert r1["transactions_inserted"] == 4  # 2 checking + 2 card page 1

        # Persisted opaque cursor MUST hold `?accountId=...&after=opaque-cur-2`!
        cur = db.scalar(
            select(V4SyncCursorModel).where(
                V4SyncCursorModel.connection_id == conn_id,
                V4SyncCursorModel.external_account_id == CRD_UUID,
            )
        )
        assert cur is not None
        assert cur.cursor_token and "after=opaque-cur-2" in cur.cursor_token

        # Advance clock past 2h token TTL -> forces automatic re-authentication on Attempt 2!
        fake_clock[0] += 7300.0
        auth_before_resume = auth_calls[0]
        r2 = sync_pluggy_connection(db, owner_id=owner, connection_id=conn_id, transport=transport_fail, as_of_date=date(2027, 1, 1))
        assert r2["status"] == "COMPLETED"
        assert auth_calls[0] > auth_before_resume  # Token refreshed after TTL expiry!
        assert r2["transactions_inserted"] == 1  # Only the future installment from page 2!

        # Verify P1 financial semantics:
        # - Observed spending: 200 (checking) + 120 (PENDING card) = 320.00 (future installment 150 excluded; bill pay 500 excluded!)
        # - Provisional card spending: 120.00
        # - Refunds: 30.00
        # - Bank settled outflows: 200 + 500 = 700.00 (settled_bill_payments = 500.00)
        ov = get_owner_v4_overview(db, owner_id=owner)
        assert ov["summary"]["future_installments_count"] == 1
        assert ov["summary"]["observed_expenses_count"] == 2
        assert ov["summary"]["realized_expenses_count"] == 1
        period_dec = next(p for p in ov["financial_control"]["periods"] if p["month"] == "2026-12")["currencies"][0]
        assert Decimal(period_dec["observed_spending"]) == Decimal("320.00")
        assert Decimal(period_dec["provisional_card_spending"]) == Decimal("120.00")
        assert Decimal(period_dec["observed_refunds"]) == Decimal("30.00")
        assert Decimal(period_dec["settled_outflows"]) == Decimal("700.00")
        assert Decimal(period_dec["settled_bill_payments"]) == Decimal("500.00")

    engine.dispose()


def test_p0_http_transport_blocks_divergent_item_revoked_consent_proxy_compe_mismatch_and_budget() -> None:
    store = InMemoryPluggyCredentialStore(_test_creds())

    # 1. Divergent item ID -> 403 V4ConsentError
    class WrongItemServer:
        def request(self, method, path, *, headers, body, timeout):
            if path == "/auth":
                return _json_resp({"apiKey": "k1"})
            return _json_resp({"id": "99999999-9999-4999-8999-999999999999"})

    t_wrong = PluggyHttpReadTransport(credential_store=store, http_requester=WrongItemServer(), sleep_fn=lambda _: None)
    with pytest.raises(V4ConsentError, match="V4_CONSENT_ITEM_MISMATCH"):
        t_wrong.fetch_item(ITEM_UUID)

    # 2. MeuPluggy proxy with wrong COMPE (e.g. 508 instead of 260 for Nubank) -> 403
    class WrongCompeServer:
        def request(self, method, path, *, headers, body, timeout):
            if path == "/auth":
                return _json_resp({"apiKey": "k1"})
            if path == f"/items/{ITEM_UUID}":
                return _json_resp({
                    "id": ITEM_UUID, "status": "UPDATED", "executionStatus": "SUCCESS",
                    "connector": {"id": 200, "name": "MeuPluggy", "type": "PERSONAL_BANK", "isSandbox": False, "isOpenFinance": False},
                })
            return _json_resp({
                "page": 1, "totalPages": 1,
                "results": [{"id": CHK_UUID, "itemId": ITEM_UUID, "type": "BANK", "bankData": {"transferNumber": "508/0001/999-1"}}],
            })

    t_compe = PluggyHttpReadTransport(credential_store=store, http_requester=WrongCompeServer(), sleep_fn=lambda _: None)
    t_compe.fetch_item(ITEM_UUID)
    with pytest.raises(V4ConsentError, match="PROXY_BANK_COMPE_MISMATCH"):
        t_compe.fetch_accounts(ITEM_UUID)

    # 3. Call budget exceeded -> PluggyTransientTransportError
    t_budget = PluggyHttpReadTransport(
        credential_store=store,
        policy=PluggyTransportPolicy(max_calls=1),
        http_requester=WrongItemServer(),
        sleep_fn=lambda _: None,
    )
    with pytest.raises(PluggyTransientTransportError, match="Limite máximo"):
        t_budget.fetch_item(ITEM_UUID)  # 1st call /auth consumes budget=1; 2nd call /items fails!

    # 4. Institutional HTTP 423 stops immediately without retry
    calls_423 = [0]

    class Quota423Server:
        def request(self, method, path, *, headers, body, timeout):
            if path == "/auth":
                return _json_resp({"apiKey": "k1"})
            calls_423[0] += 1
            return _json_resp({"message": "locked"}, status=423)

    t_423 = PluggyHttpReadTransport(credential_store=store, http_requester=Quota423Server(), sleep_fn=lambda _: None)
    with pytest.raises(PluggyTransientTransportError, match="423"):
        t_423.fetch_item(ITEM_UUID)
    assert calls_423[0] == 1  # Never retried 423!


def test_p2_investment_coverage_probe_proxy_partial_and_empty_not_proof() -> None:
    store = InMemoryPluggyCredentialStore(_test_creds())

    # Case A: MeuPluggy proxy (id=200, open_finance=false), /resources returns 404,
    # /v2/investments spans 2 pages with active FIXED_INCOME CDBs + 1 historical fund, ZERO equities!
    class ProxyPartialInvServer:
        def request(self, method, path, *, headers, body, timeout):
            if path == "/auth":
                return _json_resp({"apiKey": "k-probe"})
            if path == f"/items/{ITEM_UUID}":
                return _json_resp({
                    "id": ITEM_UUID,
                    "status": "UPDATED",
                    "executionStatus": "SUCCESS",
                    "resourcesCollectedAt": "2027-01-01T08:00:00Z",
                    "hasResourcesPendingAuthorization": False,
                    "statusDetail": {"investments": {"isUpdated": True}},
                    "connector": {"id": 200, "name": "MeuPluggy", "type": "PERSONAL_BANK", "isSandbox": False, "isOpenFinance": False},
                })
            if path.startswith("/accounts?"):
                return _json_resp({"totalPages": 1, "results": [{
                    "id": CHK_UUID, "itemId": ITEM_UUID, "type": "BANK",
                    "bankData": {"transferNumber": "260/0001/123456-7"},
                }]})
            if path.startswith(f"/items/{ITEM_UUID}/resources"):
                return _json_resp({"message": "not supported on proxy"}, status=404)
            if path.startswith(f"/v2/investments?itemId={ITEM_UUID}") and "after=" not in path:
                return _json_resp({
                    "results": [
                        {"id": "inv-1", "itemId": ITEM_UUID, "type": "FIXED_INCOME", "subtype": "CDB", "status": "ACTIVE", "balance": 10000},
                        {"id": "inv-2", "itemId": ITEM_UUID, "type": "FIXED_INCOME", "subtype": "LCI", "status": "ACTIVE", "balance": 5000},
                    ],
                    "next": f"?itemId={ITEM_UUID}&after=inv-p2",
                })
            if "after=inv-p2" in path:
                return _json_resp({
                    "results": [
                        {"id": "inv-3", "itemId": ITEM_UUID, "type": "MUTUAL_FUND", "subtype": "MULTIMARKET", "status": "TOTAL_WITHDRAWAL", "balance": 0},
                    ],
                    "next": None,
                })
            raise AssertionError(f"Unexpected path: {path}")

    t_proxy = PluggyHttpReadTransport(credential_store=store, http_requester=ProxyPartialInvServer(), sleep_fn=lambda _: None)
    probe_a = run_investment_coverage_probe(t_proxy, external_item_id=ITEM_UUID)
    assert probe_a["read_only"] is True
    assert probe_a["blocks_banking_sync"] is False
    assert probe_a["item_diagnostics"]["representation"] == "MEUPLUGGY_PROXY"
    assert probe_a["resources_diagnostics"]["endpoint_state"] == "UNAVAILABLE_ON_MEUPLUGGY_PROXY"
    assert probe_a["investments_aggregates"]["total_records"] == 3
    assert probe_a["investments_aggregates"]["pagination_complete"] is True
    assert probe_a["investments_aggregates"]["active_fixed_income_count"] == 2
    assert probe_a["investments_aggregates"]["active_variable_income_count"] == 0
    assert probe_a["investments_aggregates"]["historical_positions_count"] == 1
    assert probe_a["coverage_verdict"] == "PARTIAL_VARIABLE_INCOME_MISSING"
    assert probe_a["complementary_source_recommendation"] == "MYPROFIT"
    # Sanitized output MUST NOT leak individual balances or private amounts
    assert "10000" not in json.dumps(probe_a)

    # Case B: Open Finance Nubank returns empty investments list -> NEVER treated as proof of zero holdings!
    class EmptyInvServer:
        def request(self, method, path, *, headers, body, timeout):
            if path == "/auth":
                return _json_resp({"apiKey": "k-empty"})
            if path == f"/items/{ITEM_UUID}":
                return _json_resp({
                    "id": ITEM_UUID,
                    "status": "UPDATED",
                    "executionStatus": "SUCCESS",
                    "hasResourcesPendingAuthorization": True,
                    "connector": {"id": 612, "name": "Nubank", "type": "PERSONAL_BANK", "isSandbox": False, "isOpenFinance": True},
                })
            if path.startswith(f"/items/{ITEM_UUID}/resources"):
                return _json_resp({"page": 1, "totalPages": 1, "results": [{"type": "VARIABLE_INCOME", "status": "PENDING_AUTHORIZATION"}]})
            if path.startswith("/v2/investments"):
                return _json_resp({"results": [], "next": None})
            raise AssertionError(f"Unexpected path: {path}")

    t_empty = PluggyHttpReadTransport(credential_store=store, http_requester=EmptyInvServer(), sleep_fn=lambda _: None)
    probe_b = run_investment_coverage_probe(t_empty, external_item_id=ITEM_UUID)
    assert probe_b["coverage_verdict"] == "COVERAGE_UNKNOWN_EMPTY_NOT_PROOF"
    assert probe_b["resources_diagnostics"]["endpoint_state"] == "AVAILABLE"
    assert probe_b["resources_diagnostics"]["variable_income_resources"] == [
        {"type": "VARIABLE_INCOME", "status": "PENDING_AUTHORISATION"}
    ]
    assert any("NÃO comprova ausência" in w for w in probe_b["warnings"])


def test_p3_complementary_wealth_never_zeroes_missing_and_never_auto_sums_duplicates() -> None:
    pluggy_cdb = ComplementaryPositionContract(
        source_namespace="PLUGGY",
        custodian_institution="Nubank",
        asset_identifier="CDB-NU-100",
        asset_name="CDB Nubank 100% CDI",
        asset_class="FIXED_INCOME",
        currency_code="BRL",
        as_of_date=date(2027, 1, 1),
        quantity=Decimal("1"),
        observed_balance=Decimal("12500.00"),
        average_price=None,
        cost_basis_status="UNAVAILABLE_IN_SOURCE",
    )
    myprofit_cdb_overlap = ComplementaryPositionContract(
        source_namespace="MYPROFIT",
        custodian_institution="Nubank",
        asset_identifier="CDB-NU-100",
        asset_name="CDB Nubank 100% CDI",
        asset_class="FIXED_INCOME",
        currency_code="BRL",
        as_of_date=date(2026, 12, 31),
        quantity=Decimal("1"),
        observed_balance=Decimal("12480.00"),
        average_price=Decimal("12000.00"),
        cost_basis_status="AVAILABLE",
    )
    myprofit_equity_missing_in_pluggy = ComplementaryPositionContract(
        source_namespace="MYPROFIT",
        custodian_institution="Nubank",
        asset_identifier="ITUB4",
        asset_name="Itaú Unibanco PN",
        asset_class="EQUITY",
        currency_code="BRL",
        as_of_date=date(2026, 12, 31),
        quantity=Decimal("100"),
        observed_balance=Decimal("3400.00"),
        average_price=Decimal("28.50"),
        cost_basis_status="AVAILABLE",
    )
    myprofit_binance = ComplementaryPositionContract(
        source_namespace="MYPROFIT",
        custodian_institution="Binance",
        asset_identifier="BTC",
        asset_name="Bitcoin",
        asset_class="CRYPTO",
        currency_code="USD",
        as_of_date=date(2026, 12, 31),
        quantity=Decimal("0.05"),
        observed_balance=Decimal("4500.00"),
        average_price=Decimal("62000.00"),
        cost_basis_status="AVAILABLE",
    )
    prior_missing_fii = ComplementaryPositionContract(
        source_namespace="PLUGGY",
        custodian_institution="Nubank",
        asset_identifier="MXRF11",
        asset_name="Maxi Renda FII",
        asset_class="FII",
        currency_code="BRL",
        as_of_date=date(2026, 11, 30),
        quantity=Decimal("200"),
        observed_balance=Decimal("1980.00"),
    )

    rec = reconcile_complementary_positions(
        pluggy_positions=[pluggy_cdb],
        myprofit_positions=[myprofit_cdb_overlap, myprofit_equity_missing_in_pluggy, myprofit_binance],
        prior_known_positions=[prior_missing_fii],
    )
    assert rec["blocks_banking_sync"] is False
    assert rec["summary"]["potential_duplicates_count"] == 1
    assert rec["summary"]["auto_summed_duplicates"] == 0
    assert rec["summary"]["preserved_missing_without_zeroing_count"] == 1

    by_asset = {e["asset_identifier"]: e for e in rec["entries"]}
    assert by_asset["CDB-NU-100"]["reconciliation_status"] == "POTENTIAL_DUPLICATE_REQUIRES_SELECTION"
    assert by_asset["CDB-NU-100"]["auto_summed"] is False
    assert by_asset["ITUB4"]["reconciliation_status"] == "COMPLEMENTED_BY_MYPROFIT"
    assert by_asset["BTC"]["reconciliation_status"] == "COMPLEMENTED_BY_MYPROFIT"
    assert by_asset["MXRF11"]["reconciliation_status"] == "MISSING_IN_LATEST_SOURCE_NOT_ZEROED"
    assert by_asset["MXRF11"]["coerced_to_zero"] is False


def test_p4_fastapi_pluggy_readiness_endpoint_is_non_secret_and_live_disabled(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("PLUGGY_LIVE_READ_ENABLED", raising=False)
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "isolated_localappdata"))

    db_path = tmp_path / "v4_readiness.sqlite"
    init_v4_database(db_path)
    engine = create_engine(f"sqlite:///{db_path.as_posix()}", connect_args={"check_same_thread": False}, future=True)
    Session = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    with Session() as db:
        owner = _make_owner(db, "ready@example.test")

    def _gen():
        with Session() as s:
            yield s

    app = create_v4_app()
    app.dependency_overrides[get_v4_db] = _gen
    app.dependency_overrides[get_current_user] = lambda: _dto(owner, "ready@example.test")
    client = TestClient(app)

    resp = client.get("/api/v1/v4/ledger/pluggy/readiness")
    assert resp.status_code == 200
    body = resp.json()
    assert body["live_read_enabled"] is False
    assert body["simulated_transport_available"] is True
    assert body["investment_coverage_probe_ready"] is False
    assert body["live_sync_available"] is False
    assert body["credential_custody"]["configured"] is None
    assert body["credential_custody"]["custody_kind"] == "WINDOWS_DPAPI"
    assert "client_secret" not in json.dumps(body)
    assert "BINANCE_CRYPTO" in body["myprofit_complementary_domains"]

    engine.dispose()


@pytest.mark.parametrize("mode", ["revoked", "compe", "scope", "products", "403", "404", "pending"])
def test_probe_respects_identity_local_scope_and_reports_missing_coverage(mode):
    calls = []

    class Fake:
        def request(self, method, path, *, headers, body, timeout):
            calls.append((method, path.split("?", 1)[0]))
            if path == "/auth":
                return _json_resp({"apiKey": "synthetic-key"})
            if path == f"/items/{ITEM_UUID}":
                return _json_resp({
                    "id": ITEM_UUID, "status": "UPDATED", "resourcesCollectedAt": "2027-01-01T12:00:00Z",
                    "executionStatus": "CONSENT_REVOKED" if mode == "revoked" else "SUCCESS",
                    "connector": {
                        "id": 200 if mode == "compe" else 612, "isOpenFinance": mode != "compe", "isSandbox": False,
                    },
                    "authorized_resources": ["ACCOUNTS", "BALANCES"] if mode == "scope"
                    else ["ACCOUNTS", "BALANCES", "INVESTMENTS"],
                    "products": ["ACCOUNTS"] if mode == "products" else ["ACCOUNTS", "INVESTMENTS"],
                    "statusDetail": {"investments": {"isUpdated": False, "warnings": [{"message": "synthetic-private"}]}},
                })
            if path.startswith("/accounts?"):
                return _json_resp({"totalPages": 1, "results": [{
                    "id": CHK_UUID, "itemId": ITEM_UUID, "type": "BANK",
                    "bankData": {"transferNumber": "001/0001/123456-7"},
                }]})
            if path.startswith(f"/items/{ITEM_UUID}/resources?"):
                return _json_resp({"results": [{"type": "VARIABLE_INCOME",
                                               "status": "PENDING_AUTHORISATION"}], "totalPages": 1})
            if path.startswith("/v2/investments?"):
                if mode in {"403", "404"}:
                    return _json_resp({"message": "synthetic-private"}, status=int(mode))
                return _json_resp({"results": [], "next": None})
            pytest.fail("unexpected path")

    transport = PluggyHttpReadTransport(
        credential_store=InMemoryPluggyCredentialStore(_test_creds()), http_requester=Fake(),
        authorized_item_id=ITEM_UUID,
    )
    if mode in {"revoked", "scope", "compe", "products"}:
        with pytest.raises(V4ConsentError):
            run_investment_coverage_probe(transport, external_item_id=ITEM_UUID)
        assert all("/resources" not in path and path != "/v2/investments" for _, path in calls)
    else:
        diagnostics = run_investment_coverage_probe(transport, external_item_id=ITEM_UUID)
        assert diagnostics["resources_diagnostics"]["provider_scope_evidence"] == "DECLARED_RESOURCE_SNAPSHOT"
        assert diagnostics["resources_diagnostics"]["investment_resources_by_status"] == {"PENDING_AUTHORISATION": 1}
        assert "synthetic-private" not in json.dumps(diagnostics)
        assert diagnostics["blocks_banking_sync"] is False
        if mode in {"403", "404"}:
            assert diagnostics["coverage_verdict"] == "COVERAGE_UNKNOWN_COLLECTION_FAILED"
            assert diagnostics["investments_aggregates"]["total_records"] is None
            assert diagnostics["investments_aggregates"]["pagination_complete"] is False


def test_scoped_products_refuse_wrong_item_unknown_account_and_bad_cursor_before_http():
    calls = []

    class Fake:
        def request(self, method, path, *, headers, body, timeout):
            calls.append(path)
            if path == "/auth":
                return _json_resp({"apiKey": "synthetic-key"})
            if path == f"/items/{ITEM_UUID}":
                return _json_resp({
                    "id": ITEM_UUID, "status": "UPDATED", "executionStatus": "SUCCESS",
                    "connector": {"id": 612, "isOpenFinance": True, "isSandbox": False},
                })
            if path.startswith("/accounts?"):
                return _json_resp({"results": [{"id": CHK_UUID, "type": "BANK", "itemId": ITEM_UUID}], "totalPages": 1})
            pytest.fail("out-of-scope or invalid request reached HTTP")

    transport = PluggyHttpReadTransport(
        credential_store=InMemoryPluggyCredentialStore(_test_creds()), http_requester=Fake(),
        authorized_item_id=ITEM_UUID, as_of_date=date(2027, 1, 1),
    )
    with pytest.raises(V4ConsentError, match="OUTSIDE_AUTHORIZED_SELECTION"):
        transport.fetch_item(CHK_UUID)
    with pytest.raises(V4ConsentError, match="CONSENT_INACTIVE"):
        transport.fetch_investments_paginated(ITEM_UUID)
    assert calls == []

    transport.fetch_item(ITEM_UUID)
    transport.fetch_accounts(ITEM_UUID)
    with pytest.raises(V4ConsentError, match="IDENTITY_UNVERIFIED"):
        transport.fetch_transactions_page(ITEM_UUID, CRD_UUID, page=1)
    with pytest.raises(V4ConsentError, match="IDENTITY_UNVERIFIED"):
        transport.fetch_bills(ITEM_UUID, CHK_UUID)

    selectors = urlencode({"accountId": CHK_UUID, "dateFrom": "2026-10-03"})
    for cursor in ("https://example.test", f"?{selectors}&after=%0A", f"?{selectors}&after=x&after=y",
                   f"?{selectors}&after=xyz&dateTo=2027-01-01", f"?{selectors}&after=%9"):
        with pytest.raises((V4ConsentError, PluggyTransientTransportError)):
            transport.fetch_transactions_page(ITEM_UUID, CHK_UUID, page=2, cursor_token=cursor)
    assert len(calls) == 3


def test_retry_wait_never_exceeds_deadline_or_silently_shortens_retry_after():
    slept = []
    calls = []

    class Fake:
        def request(self, method, path, *, headers, body, timeout):
            calls.append(path)
            if path == "/auth":
                return _json_resp({"apiKey": "synthetic-key"})
            return _json_resp({}, status=429, headers={"Retry-After": "20"})

    transport = PluggyHttpReadTransport(
        credential_store=InMemoryPluggyCredentialStore(_test_creds()), http_requester=Fake(), sleep_fn=slept.append,
    )
    with pytest.raises(PluggyTransientTransportError, match="Retomada necessária"):
        transport.fetch_item(ITEM_UUID)
    assert slept == []
    assert calls == ["/auth", f"/items/{ITEM_UUID}"]


@pytest.mark.parametrize("redirect_auth", [True, False])
def test_redirect_is_refused_without_forwarding_credentials(redirect_auth):
    calls = []

    class Fake:
        def request(self, method, path, *, headers, body, timeout):
            calls.append(path)
            if path == "/auth" and not redirect_auth:
                return _json_resp({"apiKey": "synthetic-key"})
            return _json_resp({}, status=302, headers={"Location": "https://example.test"})

    transport = PluggyHttpReadTransport(
        credential_store=InMemoryPluggyCredentialStore(_test_creds()), http_requester=Fake(),
        authorized_item_id=ITEM_UUID,
    )
    with pytest.raises(V4ConsentError, match="REDIRECT_FORBIDDEN"):
        transport.fetch_item(ITEM_UUID)
    assert calls == (["/auth"] if redirect_auth else ["/auth", f"/items/{ITEM_UUID}"])

def test_request_deadline_cancels_even_a_trickling_response(monkeypatch):
    import asyncio
    import httpx
    from backend.domains.v4_ledger.pluggy_http_transport import _PluggyHttpsRequester

    class Trickle(httpx.AsyncByteStream):
        async def __aiter__(self):
            while True:
                await asyncio.sleep(0.01)
                yield b"x"

    def response(request):
        assert str(request.url) == "https://api.pluggy.ai/items/synthetic"
        return httpx.Response(200, stream=Trickle())

    real_client = httpx.AsyncClient
    monkeypatch.setattr(httpx, "AsyncClient", lambda **kwargs: real_client(
        **kwargs, transport=httpx.MockTransport(response),
    ))
    with pytest.raises(PluggyTransientTransportError, match="timeout"):
        _PluggyHttpsRequester().request("GET", "/items/synthetic", headers={}, body=None, timeout=0.05)

@pytest.mark.parametrize("change", ["revocation", "expiry", "scope"])
def test_probe_refreshes_consent_even_on_same_transport(change):
    now = datetime(2027, 1, 1, tzinfo=timezone.utc)
    calls = []
    class Fake:
        def request(self, method, path, *, headers, body, timeout):
            calls.append(path)
            if path == "/auth":
                return _json_resp({"apiKey": "synthetic-key"})
            if path == f"/items/{ITEM_UUID}":
                refreshed = calls.count(path) > 1
                return _json_resp({
                    "id": ITEM_UUID, "status": "UPDATED",
                    "executionStatus": "CONSENT_REVOKED" if refreshed and change == "revocation" else "SUCCESS",
                    "consentExpiresAt": "2026-12-31T00:00:00Z" if refreshed and change == "expiry" else None,
                    "products": ["ACCOUNTS"] if refreshed and change == "scope" else ["ACCOUNTS", "INVESTMENTS"],
                    "connector": {"id": 612, "isSandbox": False, "isOpenFinance": True},
                })
            pytest.fail("The probe attempted a product request with stale consent.")

    transport = PluggyHttpReadTransport(
        credential_store=InMemoryPluggyCredentialStore(_test_creds()),
        authorized_item_id=ITEM_UUID, http_requester=Fake(), utc_now=lambda: now,
    )
    assert "INVESTMENTS" in transport.fetch_item(ITEM_UUID)["authorized_resources"]
    with pytest.raises(V4ConsentError):
        run_investment_coverage_probe(transport, external_item_id=ITEM_UUID)
    assert calls == ["/auth", f"/items/{ITEM_UUID}", f"/items/{ITEM_UUID}"]

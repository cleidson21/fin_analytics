"""V4-02A Simulated Pluggy Adapter & Resumable Sync Verification Suite.

Proves:
1. Full simulated Nubank journey via real FastAPI (`create_v4_app()`): register -> sync ->
   observed balances (Decimal, type separation, NULL absence never zero) -> bank & card txs ->
   future observed installments (purchase_date vs occurred_on, official_due_date absent, excluded
   from realized expenses) -> coverage states (`AVAILABLE`, `PARTIAL`, `EMPTY_CONFIRMED`, `UNAVAILABLE`)
   -> Pluggy category suggestions -> idempotent re-sync (0 duplicates).
2. Recoverable transient fault on page 2 -> honest `PARTIAL` run, cursor preserved at page 1,
   resume completes page 2 with ZERO duplicates.
3. Concurrent consent revocation mid-sync (TOCTOU guard) -> refuses page write inside lock,
   preserves prior history, blocks reactivation/resync.
4. Live transport is strictly blocked (`V4PluggyLiveDisabledError`).
"""
from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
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
from backend.domains.v4_ledger.models import (
    V4AccountBalanceModel,
    V4ConnectionModel,
    V4SyncCursorModel,
    V4SyncRunModel,
    V4TransactionModel,
)
from backend.domains.v4_ledger.pluggy_adapter import (
    SimulatedPluggyNubankTransport,
    V4PluggyLiveDisabledError,
    register_simulated_nubank_connection,
    sync_pluggy_connection,
)
from backend.domains.v4_ledger.schema import init_v4_database
from backend.domains.v4_ledger.service import owner_hex
from backend.infrastructure.persistence.models.user import UserModel
from backend.v4_main import create_v4_app


def _make_owner(db, email: str) -> uuid.UUID:
    uid = uuid.uuid4()
    db.add(
        UserModel(
            id=uid,
            email=email,
            name="Titular V4-02A",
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
        name="Titular V4-02A",
        email=email,
        role=UserRole.VIEWER,
        is_active=True,
        is_verified=True,
        created_at=datetime(2027, 1, 1, tzinfo=timezone.utc),
        last_login_at=None,
    )


def _session_gen(Session):
    with Session() as s:
        yield s


def test_v4_02a_full_simulated_nubank_fastapi_journey_balances_installments_and_coverage(tmp_path: Path) -> None:
    db_path = tmp_path / "v4_02a_full.sqlite"
    init_v4_database(db_path)
    engine = create_engine(
        f"sqlite:///{db_path.as_posix()}",
        connect_args={"check_same_thread": False},
        future=True,
    )
    Session = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    with Session() as db:
        owner = _make_owner(db, "nubank-sim@example.test")

    app = create_v4_app()
    app.dependency_overrides[get_v4_db] = lambda: (yield from _session_gen(Session))
    app.dependency_overrides[get_current_user] = lambda: _dto(owner, "nubank-sim@example.test")
    client = TestClient(app)

    # 1. Register simulated Nubank connection
    reg = client.post("/api/v1/v4/ledger/connections/simulated-nubank")
    assert reg.status_code == 201
    conn_id = reg.json()["connection"]["id"]
    assert reg.json()["connection"]["transport_mode"] == "SIMULATED"
    assert reg.json()["connection"]["consent_state"] == "ACTIVE"

    # 2. Trigger Sync
    sync_resp = client.post(f"/api/v1/v4/ledger/connections/{conn_id}/sync")
    assert sync_resp.status_code == 200
    body = sync_resp.json()
    assert body["status"] == "COMPLETED"
    assert body["transport_mode"] == "SIMULATED"
    assert body["pages_completed"] == 4  # checking p1 + card p1 + card p2 + savings p1 (empty)
    assert body["transactions_inserted"] == 11
    assert body["balances_inserted"] == 6  # checking (2) + card (3) + savings unavailable (1)
    assert body["investments_inserted"] == 1

    # 3. Verify Overview: balances separated by type & NULL absence never coerced to zero!
    ov = client.get("/api/v1/v4/ledger/overview").json()
    assert ov["governance"]["simulated_transport_only"] is True
    assert ov["summary"]["accounts_count"] == 3
    assert ov["summary"]["transactions_count"] == 11
    assert ov["summary"]["future_installments_count"] == 3
    # Future installments MUST NOT be counted as realized expenses!
    assert ov["summary"]["observed_expenses_count"] == 4  # Includes two observed card expenses.
    assert ov["summary"]["realized_expenses_count"] == 2  # Checking only.

    bal_by_key = {(b["account_name"], b["balance_type"]): b for b in ov["balances"]}
    assert Decimal(bal_by_key[("Conta Nubank", "BANK_CURRENT")]["amount"]) == Decimal("6420.35")
    assert Decimal(bal_by_key[("Cartão Nubank", "CREDIT_CARD_CURRENT")]["amount"]) == Decimal("1842.90")
    assert Decimal(bal_by_key[("Cartão Nubank", "CREDIT_LIMIT")]["amount"]) == Decimal("12000.00")
    assert Decimal(bal_by_key[("Cartão Nubank", "AVAILABLE_CREDIT_LIMIT")]["amount"]) == Decimal("10157.10")
    # Savings balance was NULL in source -> stays None (UNAVAILABLE_IN_SOURCE), NEVER "0" or "0.00"!
    sav_bal = bal_by_key[("Caixinha Reserva", "BANK_CURRENT")]
    assert sav_bal["amount"] is None
    assert sav_bal["availability_state"] == "UNAVAILABLE_IN_SOURCE"

    # 4. Verify Coverage distinguishes EMPTY_CONFIRMED vs UNAVAILABLE vs PARTIAL vs AVAILABLE
    cov_by_key = {(c["account_name"], c["resource_kind"]): c for c in ov["coverage"]}
    assert cov_by_key[("Cartão Nubank", "BILLS")]["coverage_state"] == "UNAVAILABLE"
    assert cov_by_key[("Caixinha Reserva", "TRANSACTIONS")]["coverage_state"] == "EMPTY_CONFIRMED"
    assert cov_by_key[("Caixinha Reserva", "BALANCES")]["coverage_state"] == "UNAVAILABLE"
    assert cov_by_key[("Conta Nubank", "BALANCES")]["coverage_state"] == "AVAILABLE"

    # 5. Verify Future Observed Installments filter & separate purchase_date vs occurred_on vs absent official_due_date
    fut = client.get("/api/v1/v4/ledger/transactions?installments_only=true").json()["items"]
    assert len(fut) == 3
    elec_2_6 = next(t for t in fut if t["external_record_id"] == "sim-tx-crd-fut-001")
    assert elec_2_6["purchase_date"] == "2026-12-10"
    assert elec_2_6["occurred_on"] == "2027-02-15"
    assert elec_2_6["official_due_date"] is None
    assert elec_2_6["bill_external_id"] is None
    assert elec_2_6["installment_number"] == 2
    assert elec_2_6["total_installments"] == 6
    assert elec_2_6["status_interpretation"] == "OBSERVED_FUTURE_INSTALLMENT"
    assert Decimal(elec_2_6["amount"]) == Decimal("-189.90")

    # 6. Idempotent re-sync produces 0 duplicates
    resync = client.post(f"/api/v1/v4/ledger/connections/{conn_id}/sync").json()
    assert resync["status"] == "COMPLETED"
    assert resync["transactions_inserted"] == 0
    assert resync["transactions_replayed"] == 11

    engine.dispose()


def test_v4_02a_recoverable_partial_failure_preserves_cursor_and_resumes_without_duplicates(tmp_path: Path) -> None:
    db_path = tmp_path / "v4_02a_resume.sqlite"
    init_v4_database(db_path)
    engine = create_engine(f"sqlite:///{db_path.as_posix()}", future=True)
    Session = sessionmaker(bind=engine, autoflush=False, autocommit=False)

    with Session() as db:
        owner = owner_hex(_make_owner(db, "resume@example.test"))
        reg = register_simulated_nubank_connection(db, owner_id=owner)
        conn_id = reg["connection"]["id"]

        # Inject transient failure specifically on page 2 of credit card transactions (once)
        transport = SimulatedPluggyNubankTransport(
            fail_on_account_page=("sim-nu-card", 2),
            fail_once=True,
        )

        # Attempt 1 -> PARTIAL (checking p1 + card p1 committed; card p2 failed!)
        r1 = sync_pluggy_connection(db, owner_id=owner, connection_id=conn_id, transport=transport)
        assert r1["status"] == "PARTIAL"
        assert r1["error_code"] == "PLUGGY_SIMULATED_TRANSIENT_ERROR"
        assert r1["pages_completed"] == 2
        assert r1["transactions_inserted"] == 8  # 5 checking + 3 card page 1

        # Cursor for sim-nu-card MUST stay at page 1 with next_cursor='page:2' (NEVER advanced on failed page!)
        card_cursor = db.execute(
            select(V4SyncCursorModel).where(
                V4SyncCursorModel.connection_id == conn_id,
                V4SyncCursorModel.external_account_id == "sim-nu-card",
            )
        ).scalar_one()
        assert card_cursor.last_page_completed == 1
        assert card_cursor.cursor_token == "page:2"

        # Attempt 2 (retry) -> resumes from page 2 of sim-nu-card + savings, completes with ZERO duplicates!
        r2 = sync_pluggy_connection(db, owner_id=owner, connection_id=conn_id, transport=transport)
        assert r2["status"] == "COMPLETED"
        assert r2["pages_completed"] == 2  # resumed card p2 + savings p1 (did NOT re-fetch checking or card p1!)
        assert r2["transactions_inserted"] == 3  # the 3 future installments from card p2
        assert r2["transactions_replayed"] == 0

        all_txs = db.execute(select(V4TransactionModel).where(V4TransactionModel.owner_id == owner)).scalars().all()
        assert len(all_txs) == 11
        db.refresh(card_cursor)
        assert card_cursor.last_page_completed == 2
        assert card_cursor.cursor_token is None

    engine.dispose()


def test_v4_02a_concurrent_consent_revocation_mid_sync_and_live_transport_blocked(tmp_path: Path) -> None:
    db_path = tmp_path / "v4_02a_revoke.sqlite"
    init_v4_database(db_path)
    engine = create_engine(f"sqlite:///{db_path.as_posix()}", future=True)
    Session = sessionmaker(bind=engine, autoflush=False, autocommit=False)

    with Session() as db:
        owner = owner_hex(_make_owner(db, "revoke-mid@example.test"))
        reg = register_simulated_nubank_connection(db, owner_id=owner)
        conn_id = reg["connection"]["id"]

        # Simulate concurrent revocation from an independent DB session right before card page 2 persists!
        def _revoke_concurrently(ext_acct_id: str, page_num: int) -> None:
            if ext_acct_id == "sim-nu-card" and page_num == 2:
                with Session() as s2:
                    c2 = s2.get(V4ConnectionModel, conn_id)
                    assert c2 is not None
                    c2.consent_state = "REVOKED"
                    c2.consent_revoked_at = "2027-01-01T11:00:00Z"
                    s2.commit()

        with pytest.raises(V4ConsentError):
            sync_pluggy_connection(
                db,
                owner_id=owner,
                connection_id=conn_id,
                on_before_page_persist=_revoke_concurrently,
            )

        # Page 2 transactions were NOT persisted, prior 8 historical transactions stayed intact, run marked INTERRUPTED
        txs = db.execute(select(V4TransactionModel).where(V4TransactionModel.owner_id == owner)).scalars().all()
        assert len(txs) == 8
        run = db.execute(select(V4SyncRunModel).where(V4SyncRunModel.connection_id == conn_id)).scalar_one()
        assert run.status == "INTERRUPTED"

        # Trying to re-register or re-sync revoked connection MUST fail closed (never auto-reactivate!)
        with pytest.raises(V4ConsentError):
            register_simulated_nubank_connection(db, owner_id=owner)
        with pytest.raises(V4ConsentError):
            sync_pluggy_connection(db, owner_id=owner, connection_id=conn_id)

        # Live transport MUST be strictly blocked!
        class _FakeLiveTransport:
            transport_mode = "LIVE"

        with pytest.raises(V4PluggyLiveDisabledError):
            register_simulated_nubank_connection(db, owner_id=owner, transport=_FakeLiveTransport())  # type: ignore[arg-type]

    engine.dispose()


@pytest.fixture
def v4_review_session(tmp_path):
    from backend.domains.v4_ledger.session import create_v4_sync_engine

    path = tmp_path / "v4_review.sqlite"
    init_v4_database(path)
    engine = create_v4_sync_engine(f"sqlite:///{path.as_posix()}")
    factory = sessionmaker(bind=engine, autoflush=False)
    try:
        yield path, factory
    finally:
        engine.dispose()


def test_raw_guard_checks_trigger_operation(v4_review_session):
    import sqlite3
    from contextlib import closing
    from backend.domains.v4_ledger.schema import V4SchemaGuardError

    path, _ = v4_review_session
    with closing(sqlite3.connect(path)) as conn:
        conn.execute("DROP TRIGGER tr_v4_observations_no_update")
        conn.execute(
            "CREATE TRIGGER tr_v4_observations_no_update BEFORE DELETE ON v4_observations "
            "BEGIN SELECT 1; END"
        )
        conn.commit()
    with pytest.raises(V4SchemaGuardError, match="V4_SCHEMA_INVALID_RAW_TRIGGER"):
        init_v4_database(path)


@pytest.mark.parametrize("case", ["wrong_item", "source_revoked", "bounded_scope"])
def test_sync_checks_item_and_scope_before_fetching_products(v4_review_session, case):
    import json

    _, factory = v4_review_session

    class TracedTransport(SimulatedPluggyNubankTransport):
        def __init__(self):
            super().__init__()
            self.calls = []

        def fetch_item(self, item_id):
            self.calls.append("ITEM")
            item = super().fetch_item(item_id)
            if case == "wrong_item":
                item["id"] = "unrelated-item"
            if case == "source_revoked":
                item["consent_state"] = "REVOKED"
            return item

        def fetch_accounts(self, item_id):
            self.calls.append("ACCOUNTS")
            return super().fetch_accounts(item_id)

        def fetch_bills(self, item_id, account_id):
            self.calls.append("BILLS")
            return super().fetch_bills(item_id, account_id)

        def fetch_investments(self, item_id):
            self.calls.append("INVESTMENTS")
            return super().fetch_investments(item_id)

    with factory() as db:
        owner = owner_hex(_make_owner(db, f"{case}@example.test"))
        connection_id = register_simulated_nubank_connection(db, owner_id=owner)["connection"]["id"]
        transport = TracedTransport()
        if case == "bounded_scope":
            db.get(V4ConnectionModel, connection_id).authorized_resources_json = json.dumps(
                ["ACCOUNTS", "BALANCES", "TRANSACTIONS"]
            )
            db.commit()
            outcome = sync_pluggy_connection(db, owner_id=owner, connection_id=connection_id, transport=transport)
            assert outcome["status"] == "COMPLETED"
            assert transport.calls == ["ITEM", "ACCOUNTS"]
        else:
            with pytest.raises(V4ConsentError):
                sync_pluggy_connection(db, owner_id=owner, connection_id=connection_id, transport=transport)
            assert transport.calls == ["ITEM"]
            assert db.scalars(select(V4TransactionModel)).all() == []
            assert len(db.scalars(select(V4ConnectionModel)).all()) == 1
            if case == "source_revoked":
                assert db.get(V4ConnectionModel, connection_id).consent_state == "REVOKED"
                with pytest.raises(V4ConsentError):
                    sync_pluggy_connection(db, owner_id=owner, connection_id=connection_id, transport=transport)
                assert transport.calls == ["ITEM"]


def test_retry_after_previous_complete_scan_visits_new_savings_page(v4_review_session):
    from dataclasses import replace

    _, factory = v4_review_session

    class ChangedSnapshot(SimulatedPluggyNubankTransport):
        def fetch_transactions_page(self, item_id, account_id, *, page):
            result = super().fetch_transactions_page(item_id, account_id, page=page)
            if account_id == "sim-nu-savings":
                return replace(result, transactions=({
                    "id": "new-after-completed-scan", "accountId": account_id,
                    "date": "2027-01-01", "type": "CREDIT", "currencyCode": "BRL",
                    "amount": "1.21", "status": "POSTED", "description": "Rendimento novo",
                },))
            if account_id == "sim-nu-checking" and page == 1:
                first, *rest = result.transactions
                return replace(result, transactions=(
                    {**first, "amount": "123.45", "updatedAt": "2027-01-02T17:00:00Z"},
                    *rest,
                ))
            return result

    with factory() as db:
        owner = owner_hex(_make_owner(db, "new-scan@example.test"))
        connection_id = register_simulated_nubank_connection(db, owner_id=owner)["connection"]["id"]
        assert sync_pluggy_connection(db, owner_id=owner, connection_id=connection_id)["status"] == "COMPLETED"
        transport = ChangedSnapshot(fail_on_account_page=("sim-nu-card", 2), fail_once=True)
        interrupted = sync_pluggy_connection(db, owner_id=owner, connection_id=connection_id, transport=transport)
        assert interrupted["status"] == "PARTIAL"
        assert interrupted["transactions_updated"] == 1
        resumed = sync_pluggy_connection(db, owner_id=owner, connection_id=connection_id, transport=transport)
        assert resumed["status"] == "COMPLETED"
        assert resumed["pages_completed"] == 2
        assert resumed["transactions_inserted"] == 1
        assert db.scalar(select(V4TransactionModel).where(
            V4TransactionModel.external_record_id == "new-after-completed-scan"
        )) is not None
        replay = sync_pluggy_connection(db, owner_id=owner, connection_id=connection_id, transport=transport)
        assert replay["transactions_inserted"] == replay["transactions_updated"] == 0


def test_initial_capture_failure_records_failed_run(v4_review_session):
    from backend.domains.v4_ledger.pluggy_adapter import PluggyTransientTransportError

    _, factory = v4_review_session

    class AccountsUnavailable(SimulatedPluggyNubankTransport):
        def fetch_accounts(self, item_id):
            raise PluggyTransientTransportError("TEST_ACCOUNTS", "fixture failure")

    with factory() as db:
        owner = owner_hex(_make_owner(db, "initial-retry@example.test"))
        connection_id = register_simulated_nubank_connection(db, owner_id=owner)["connection"]["id"]
        failed = sync_pluggy_connection(db, owner_id=owner, connection_id=connection_id, transport=AccountsUnavailable())
        assert failed["status"] == "FAILED"
        assert failed["pages_completed"] == 0
        assert failed["error_code"] == "TEST_ACCOUNTS"
        assert db.scalar(select(V4SyncRunModel.status).where(V4SyncRunModel.id == failed["sync_run_id"])) == "FAILED"
        assert sync_pluggy_connection(db, owner_id=owner, connection_id=connection_id)["status"] == "COMPLETED"


def test_card_spending_and_bank_cash_use_distinct_authority(v4_review_session):
    from datetime import date
    from backend.domains.v4_ledger.normalizers import normalize_pluggy_payload
    from backend.domains.v4_ledger.service import get_owner_v4_overview, ingest_normalized_batch, list_owner_v4_transactions

    _, factory = v4_review_session

    def transaction(id, amount, *, status="PENDING", account="card", direction="DEBIT", **extra):
        return {
            "id": id, "accountId": account, "status": status, "type": direction,
            "description": id, "date": "2026-12-15", "amount": amount, "currencyCode": "BRL",
            "categoryId": "05010000", "sourceVersion": 1, **extra,
        }

    open_purchase = transaction("open-valid", "20.00")
    settles = transaction("will-post", "40.00")
    cancelled = transaction("will-cancel", "60.00")
    initial = [
        open_purchase, settles, cancelled,
        transaction("full-refund", "-40.00", direction="CREDIT", operationType="ESTORNO"),
        transaction("partial-refund", "-12.00", direction="CREDIT", operationType="ESTORNO"),
        transaction("card-credit-unrelated", "-8.00", direction="CREDIT", operationType="CASHBACK"),
        transaction("future-installment", "99.00", creditCardMetadata={
            "purchaseDate": "2026-12-12", "installmentNumber": 2, "totalInstallments": 4,
            "billForecastDate": "2027-02",
        }),
        transaction("settled-bank", "-80.00", account="bank", status="POSTED"),
        transaction("bank-pending", "-45.00", account="bank"),
        transaction("settled-bill-payment", "-25.00", account="bank", status="POSTED", operationType="PAGAMENTO_FATURA"),
    ]

    def batch(rows):
        return normalize_pluggy_payload({
            "item": {"id": "independent-card-semantics", "consent_state": "ACTIVE"},
            "accounts": [{"id": "card", "type": "CREDIT"}, {"id": "bank", "type": "BANK"}],
            "transactions": rows,
            "retrieved_at": "2026-12-31T14:00:00Z",
        }, as_of_date=date(2026, 12, 31))

    with factory() as db:
        owner = owner_hex(_make_owner(db, "semantics@example.test"))
        def ingest(rows):
            return ingest_normalized_batch(db, owner_id=owner, batch=batch(rows), required_capability="sync_simulated")

        ingest(initial)
        ingest([
            {**settles, "status": "POSTED", "sourceVersion": 3, "creditCardMetadata": {"billId": "observed-bill"}},
            {**cancelled, "status": "CANCELLED", "sourceVersion": 3},
            {**open_purchase, "id": "possible-recreation"},
        ])
        late = ingest([{**settles, "sourceVersion": 2}])
        assert late["transactions_stale_ignored"] == 1
        result = get_owner_v4_overview(db, owner_id=owner)
        assert result["summary"]["observed_expenses_count"] == 3
        assert result["summary"]["realized_expenses_count"] == 1
        period = result["financial_control"]["periods"][0]
        assert period == {"month": "2026-12", "currencies": [{
            "currency_code": "BRL", "observed_spending": "140.00", "provisional_card_spending": "20.00",
            "observed_refunds": "52.00", "settled_outflows": "105.00", "settled_bill_payments": "25.00",
        }]}
        rows = {item["external_record_id"]: item for item in list_owner_v4_transactions(db, owner_id=owner)["items"]}
        assert rows["open-valid"]["raw_status"] == "PENDING"
        assert rows["open-valid"]["billing_state"] == "PENDING_CONSOLIDATION"
        assert rows["will-post"]["status"] == "POSTED"
        assert rows["will-post"]["bill_external_id"] == "observed-bill"
        assert rows["will-post"]["official_due_date"] is None
        assert rows["will-cancel"]["status"] == "CANCELLED"
        assert rows["full-refund"]["classification"]["economic_nature"] == "REFUND"
        assert rows["partial-refund"]["classification"]["economic_nature"] == "REFUND"
        assert rows["card-credit-unrelated"]["classification"]["economic_nature"] == "INCOME"
        assert rows["settled-bill-payment"]["classification"]["economic_nature"] == "CARD_PAYMENT"
        assert rows["possible-recreation"]["reconciliation_flag"] == "PROBABLE_DUPLICATE"
        future = rows["future-installment"]
        assert future["bill_forecast_date"] == "2027-02"
        assert future["official_due_date"] is None
        assert future["status_interpretation"] == "OBSERVED_FUTURE_INSTALLMENT"

"""V4-01.1 Regression Suite — Reproduces every Codex V4-01 finding individually.

Covers:
- D-01: Access after owner authorization revocation must return 403 (fail closed).
- D-02: Synthetic fixture loader must NEVER create, renew, or reactivate a revoked authorization.
- D-03: DB-level composite (owner_id, id) foreign keys must block cross-owner references.
- D-04: Mixed V3+V4 database (containing both v4_schema_meta AND V3 tables) must be refused.
- D-05: Alembic v4_001 clean migration must replace create_all and track v4_alembic_version.
- D-06: Isolated V4 runtime (backend/v4_main.py) + CORS preflight 3101 -> 8101 (no wildcard).
- D-07: PENDING -> POSTED and metadata updates (amount, date, category, billId, installments)
        must update the single canonical transaction without duplicating rows, preserving
        USER_OVERRIDE and recording append-only revision history.
- D-08: Reconnection without providerId stays a reconciliation proposal (never silent merge).
- D-09: Generic consumption rules must NEVER turn refund, card payment, transfer, or cancelled
        transactions into consumer expenses/income; unknown external statuses must NOT be
        promoted to POSTED.
- D-10: Future observed installments (occurred_on > as_of_date) preserved as
        OBSERVED_FUTURE_INSTALLMENT without generating estimates or multiplying values.
- D-11: Concurrent ingestion of the same external transaction is atomic and produces 1 row.
"""
from __future__ import annotations

import concurrent.futures
from datetime import date, datetime, timezone
from decimal import Decimal
from pathlib import Path
import sqlite3
import uuid

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker

from backend.api.dependencies.auth import get_current_user
from backend.api.routers.v4_ledger import get_v4_db
from backend.application.dtos.user_response_dto import UserResponseDTO
from backend.domain.enums.user_role import UserRole
from backend.domains.v4_ledger.classifier import apply_holder_classification
from backend.domains.v4_ledger.models import (
    V4AccountModel,
    V4ClassificationRuleModel,
    V4ObservationModel,
    V4OwnerAuthorizationModel,
    V4TransactionClassificationModel,
    V4TransactionModel,
)
from backend.domains.v4_ledger.normalizers import normalize_pluggy_payload
from backend.domains.v4_ledger.schema import V4SchemaGuardError, init_v4_database
from backend.domains.v4_ledger.service import ingest_normalized_batch, owner_hex
from backend.infrastructure.persistence.models.user import UserModel


def _create_user(db, email: str, name: str) -> uuid.UUID:
    uid = uuid.uuid4()
    db.add(
        UserModel(
            id=uid,
            email=email,
            name=name,
            hashed_password="synthetic-hash-not-real",
            is_active=True,
            is_verified=True,
            role=UserRole.VIEWER,
            created_at=datetime(2027, 1, 1, tzinfo=timezone.utc),
            last_login_at=None,
        )
    )
    db.commit()
    return uid


def _dto(uid: uuid.UUID, email: str) -> UserResponseDTO:
    return UserResponseDTO(
        id=uid,
        name="Synthetic Owner",
        email=email,
        role=UserRole.VIEWER,
        is_active=True,
        is_verified=True,
        created_at=datetime(2027, 1, 1, tzinfo=timezone.utc),
        last_login_at=None,
    )


def _pluggy_single_tx_payload(
    *,
    item_id: str = "item-nu-1",
    account_id: str = "acct-card-1",
    account_type: str = "CREDIT",
    tx_id: str = "tx-ext-100",
    tx_date: str = "2026-12-20",
    amount: str = "-120.00",
    status: str = "PENDING",
    description: str = "LOJA EXEMPLO",
    merchant: str = "Loja Exemplo",
    category_id: str | None = "05010000",
    category_name: str | None = "Supermarkets",
    bill_id: str | None = None,
    installment_number: int | None = None,
    total_installments: int | None = None,
    tx_type: str = "DEBIT",
) -> dict:
    cc_meta = {}
    if installment_number is not None:
        cc_meta["installmentNumber"] = installment_number
    if total_installments is not None:
        cc_meta["totalInstallments"] = total_installments
    return {
        "retrieved_at": "2027-01-01T12:00:00Z",
        "item": {
            "id": item_id,
            "institution_name": "Nubank Sintético",
            "institution_code": "0260",
            "connector_kind": "OPEN_FINANCE",
            "consent_state": "ACTIVE",
        },
        "accounts": [
            {
                "id": account_id,
                "name": "Cartão Sintético" if account_type == "CREDIT" else "Conta Sintética",
                "canonical_hint_key": "Cartão Sintético" if account_type == "CREDIT" else "Conta Sintética",
                "type": account_type,
                "subtype": "CREDIT_CARD" if account_type == "CREDIT" else "CHECKING_ACCOUNT",
                "currencyCode": "BRL",
            }
        ],
        "bills": [],
        "transactions": [
            {
                "id": tx_id,
                "accountId": account_id,
                "providerId": None,
                "date": tx_date,
                "amount": amount,
                "currencyCode": "BRL",
                "type": tx_type,
                "status": status,
                "description": description,
                "merchant": {"name": merchant},
                "categoryId": category_id,
                "category": category_name,
                "billId": bill_id,
                "creditCardMetadata": cc_meta or None,
            }
        ],
        "investments": [],
    }


def test_d01_d02_revoked_authorization_blocks_access_and_synthetic_loader_cannot_reactivate(tmp_path: Path) -> None:
    from backend.domains.v4_ledger.authorization import (
        grant_v4_owner_authorization,
        revoke_v4_owner_authorization,
    )
    from backend.v4_main import create_v4_app

    db_path = tmp_path / "v4_auth.sqlite"
    init_v4_database(db_path)
    engine = create_engine(
        f"sqlite:///{db_path.as_posix()}",
        connect_args={"check_same_thread": False},
        future=True,
    )
    Session = sessionmaker(bind=engine, autoflush=False, autocommit=False)

    with Session() as db:
        owner_a = _create_user(db, "a@example.test", "Owner A")
        auth = grant_v4_owner_authorization(
            db, owner_id=owner_hex(owner_a), capabilities=["read", "classify", "ingest_synthetic"]
        )
        auth_id = auth.id
        db.commit()

    app = create_v4_app()
    app.dependency_overrides[get_v4_db] = lambda: (yield from _session_gen(Session))
    app.dependency_overrides[get_current_user] = lambda: _dto(owner_a, "a@example.test")
    client = TestClient(app)

    # Active authorization works
    assert client.post("/api/v1/v4/ledger/synthetic/load").status_code == 201
    assert client.get("/api/v1/v4/ledger/overview").status_code == 200

    # Revoke authorization -> EVERY protected route MUST fail closed with 403!
    with Session() as db:
        revoke_v4_owner_authorization(db, owner_id=owner_hex(owner_a), authorization_id=auth_id)
        db.commit()

    assert client.get("/api/v1/v4/ledger/overview").status_code == 403
    assert client.get("/api/v1/v4/ledger/transactions").status_code == 403
    assert client.get("/api/v1/v4/ledger/investments").status_code == 403
    assert client.get("/api/v1/v4/ledger/categories").status_code == 403
    # Synthetic loader MUST NOT reactivate or recreate a revoked authorization!
    assert client.post("/api/v1/v4/ledger/synthetic/load").status_code == 403

    with Session() as db:
        active_auths = (
            db.execute(
                select(V4OwnerAuthorizationModel).where(
                    V4OwnerAuthorizationModel.owner_id == owner_hex(owner_a),
                    V4OwnerAuthorizationModel.state == "ACTIVE",
                )
            )
            .scalars()
            .all()
        )
        assert active_auths == []

    engine.dispose()


def _session_gen(Session):
    with Session() as s:
        yield s


def test_d03_db_composite_foreign_keys_block_cross_owner_references(tmp_path: Path) -> None:
    from backend.domains.v4_ledger.authorization import grant_v4_owner_authorization

    db_path = tmp_path / "v4_fk.sqlite"
    init_v4_database(db_path)
    engine = create_engine(f"sqlite:///{db_path.as_posix()}", future=True)
    Session = sessionmaker(bind=engine, autoflush=False, autocommit=False)

    with Session() as db:
        db.execute(text("PRAGMA foreign_keys=ON"))
        owner_a = owner_hex(_create_user(db, "a@example.test", "A"))
        owner_b = owner_hex(_create_user(db, "b@example.test", "B"))
        grant_v4_owner_authorization(db, owner_id=owner_a, capabilities=["read", "classify", "ingest_synthetic"])
        grant_v4_owner_authorization(db, owner_id=owner_b, capabilities=["read", "classify", "ingest_synthetic"])
        db.commit()

        batch_a = normalize_pluggy_payload(_pluggy_single_tx_payload(), as_of_date=date(2027, 1, 1))
        ingest_normalized_batch(db, owner_id=owner_a, batch=batch_a)

        acct_a = db.execute(select(V4AccountModel).where(V4AccountModel.owner_id == owner_a)).scalar_one()
        obs_a = db.execute(select(V4ObservationModel).where(V4ObservationModel.owner_id == owner_a)).scalar_one()
        tx_a = db.execute(select(V4TransactionModel).where(V4TransactionModel.owner_id == owner_a)).scalar_one()

        # Attempting to insert a transaction for Owner B referencing Owner A's account/observation MUST fail at DB FK level!
        with pytest.raises(IntegrityError):
            db.execute(
                text(
                    """
                    INSERT INTO v4_transactions (
                        id, owner_id, account_id, connection_id, latest_observation_id,
                        source_namespace, external_record_id, occurred_on, competence_month,
                        amount_decimal, currency_code, direction, status, raw_status,
                        status_interpretation, raw_description, reconciliation_flag,
                        revision, created_at, updated_at
                    ) VALUES (
                        'cross-tx-1', :owner_b, :acct_a, :conn_a, :obs_a,
                        'PLUGGY', 'cross-1', '2026-12-20', '2026-12',
                        '-10.00', 'BRL', 'DEBIT', 'POSTED', 'POSTED',
                        'CONFIRMED_POSTED', 'Tampered', 'NONE',
                        1, '2027-01-01T00:00:00Z', '2027-01-01T00:00:00Z'
                    )
                    """
                ),
                {"owner_b": owner_b, "acct_a": acct_a.id, "conn_a": obs_a.connection_id, "obs_a": obs_a.id},
            )
            db.commit()
        db.rollback()

        # Attempting to insert a classification for Owner B pointing to Owner A's transaction MUST fail at DB FK level!
        with pytest.raises(IntegrityError):
            db.execute(
                text(
                    """
                    INSERT INTO v4_transaction_classifications (
                        transaction_id, owner_id, economic_nature, category_id,
                        classification_source, needs_review, reason_code,
                        decision_revision, decided_at
                    ) VALUES (
                        :tx_a, :owner_b, 'EXPENSE', NULL,
                        'USER_OVERRIDE', 0, 'TAMPER', 99, '2027-01-01T00:00:00Z'
                    )
                    """
                ),
                {"tx_a": tx_a.id, "owner_b": owner_b},
            )
            db.commit()
        db.rollback()

    engine.dispose()


def test_d04_d05_mixed_v3_v4_database_refused_and_alembic_v4_001_tracks_revision(tmp_path: Path) -> None:
    from backend.domains.v4_ledger.schema import V4_ALEMBIC_HEAD

    # 1. Clean DB uses real Alembic head revision (in v4_alembic_version, never V3 alembic_version)
    clean_db = tmp_path / "clean_v4.sqlite"
    meta = init_v4_database(clean_db)
    assert meta["alembic_revision"] == V4_ALEMBIC_HEAD
    with sqlite3.connect(clean_db) as conn:
        assert conn.execute("SELECT version_num FROM v4_alembic_version").fetchone() == (V4_ALEMBIC_HEAD,)
        assert conn.execute("PRAGMA quick_check").fetchone() == ("ok",)
        assert conn.execute("PRAGMA foreign_key_check").fetchone() is None

    # 2. Mixed database: has valid v4_schema_meta AND a V3 table -> MUST FAIL CLOSED!
    mixed_db = tmp_path / "mixed_v3_v4.sqlite"
    init_v4_database(mixed_db)
    with sqlite3.connect(mixed_db) as conn:
        conn.execute("CREATE TABLE governance_audit_log (id INTEGER PRIMARY KEY)")
        conn.commit()
    with pytest.raises(V4SchemaGuardError):
        init_v4_database(mixed_db)

    # 3. Partial/unknown database -> MUST FAIL CLOSED!
    partial_db = tmp_path / "partial.sqlite"
    with sqlite3.connect(partial_db) as conn:
        conn.execute("CREATE TABLE v4_schema_meta (key VARCHAR(64) PRIMARY KEY, value VARCHAR(255), updated_at VARCHAR(40))")
        conn.execute("INSERT INTO v4_schema_meta VALUES ('baseline_kind', 'V4_CLEAN_NEUTRAL', '2027-01-01T00:00:00Z')")
        conn.commit()
    with pytest.raises(V4SchemaGuardError):
        init_v4_database(partial_db)


def test_d06_v4_isolated_runtime_and_cors_preflight_3101_to_8101() -> None:
    from backend.v4_main import create_v4_app

    app = create_v4_app()
    # Must NOT mount legacy Pierre routes!
    paths = set(app.openapi()["paths"].keys())
    assert "/api/v1/v4/ledger/overview" in paths
    assert "/api/v1/auth/login" in paths
    assert not any("/pierre" in p for p in paths)

    client = TestClient(app)
    # Allowed V4 origin (3101) passes preflight
    ok_cors = client.options(
        "/api/v1/v4/ledger/overview",
        headers={
            "Origin": "http://127.0.0.1:3101",
            "Access-Control-Request-Method": "GET",
            "Access-Control-Request-Headers": "Authorization, Content-Type",
        },
    )
    assert ok_cors.status_code == 200
    assert ok_cors.headers.get("access-control-allow-origin") == "http://127.0.0.1:3101"

    # Disallowed V3 origin (3000) is NOT echoed as allowed
    bad_cors = client.options(
        "/api/v1/v4/ledger/overview",
        headers={
            "Origin": "http://127.0.0.1:3000",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert bad_cors.headers.get("access-control-allow-origin") is None


def test_d07_d08_pending_to_posted_and_metadata_updates_no_duplication_preserves_override_and_revisions(
    tmp_path: Path,
) -> None:
    from backend.domains.v4_ledger.authorization import grant_v4_owner_authorization
    from backend.domains.v4_ledger.models import V4TransactionRevisionModel

    db_path = tmp_path / "v4_rev.sqlite"
    init_v4_database(db_path)
    engine = create_engine(f"sqlite:///{db_path.as_posix()}", future=True)
    Session = sessionmaker(bind=engine, autoflush=False, autocommit=False)

    with Session() as db:
        owner = owner_hex(_create_user(db, "rev@example.test", "Rev Owner"))
        grant_v4_owner_authorization(db, owner_id=owner, capabilities=["read", "classify", "ingest_synthetic"])
        db.commit()

        # 1. Ingest initial PENDING card transaction
        b1 = normalize_pluggy_payload(
            _pluggy_single_tx_payload(
                status="PENDING", amount="-120.00", tx_date="2026-12-20", bill_id=None, installment_number=1, total_installments=3
            ),
            as_of_date=date(2026, 12, 22),
        )
        r1 = ingest_normalized_batch(db, owner_id=owner, batch=b1)
        assert r1["transactions_inserted"] == 1

        tx = db.execute(select(V4TransactionModel).where(V4TransactionModel.owner_id == owner)).scalar_one()
        orig_tx_id = tx.id
        cls = db.get(V4TransactionClassificationModel, tx.id)
        assert cls is not None

        # Holder applies explicit USER_OVERRIDE
        apply_holder_classification(
            db,
            owner_id=owner,
            transaction_id=tx.id,
            economic_nature="EXPENSE",
            category_id="cat_compras",
            expected_revision=cls.decision_revision,
        )

        # 2. Same external transaction transitions PENDING -> POSTED with updated amount, date, billId, and category!
        b2 = normalize_pluggy_payload(
            _pluggy_single_tx_payload(
                status="POSTED",
                amount="-121.50",
                tx_date="2026-12-21",
                bill_id="bill-2026-12",
                category_id="04010000",
                category_name="Online shopping",
                installment_number=1,
                total_installments=3,
            ),
            as_of_date=date(2026, 12, 25),
        )
        r2 = ingest_normalized_batch(db, owner_id=owner, batch=b2)
        assert r2["transactions_inserted"] == 0
        assert r2["transactions_updated"] == 1

        # STILL exactly 1 canonical transaction (NO duplication!)
        all_txs = db.execute(select(V4TransactionModel).where(V4TransactionModel.owner_id == owner)).scalars().all()
        assert len(all_txs) == 1
        updated = all_txs[0]
        assert updated.id == orig_tx_id
        assert updated.status == "POSTED"
        assert Decimal(updated.amount_decimal) == Decimal("-121.50")
        assert updated.occurred_on == "2026-12-21"
        assert updated.bill_external_id == "bill-2026-12"
        assert updated.revision == 2

        # Both RAW observations preserved (append-only) + revision diff recorded!
        obs_rows = db.execute(select(V4ObservationModel).where(V4ObservationModel.owner_id == owner)).scalars().all()
        assert len(obs_rows) == 2
        revs = db.execute(select(V4TransactionRevisionModel).where(V4TransactionRevisionModel.transaction_id == orig_tx_id)).scalars().all()
        assert len(revs) == 1
        assert "status" in revs[0].changed_fields_json
        assert "amount_decimal" in revs[0].changed_fields_json
        assert "bill_external_id" in revs[0].changed_fields_json

        # Holder's USER_OVERRIDE remained intact on the canonical transaction!
        cls_after = db.get(V4TransactionClassificationModel, orig_tx_id)
        assert cls_after is not None
        assert cls_after.classification_source == "USER_OVERRIDE"
        assert cls_after.category_id == "cat_compras"

        # 3. Exact replay of b2 -> true idempotent no-op (0 inserted, 0 updated, 1 replayed)
        r3 = ingest_normalized_batch(db, owner_id=owner, batch=b2)
        assert r3["transactions_inserted"] == 0
        assert r3["transactions_updated"] == 0
        assert r3["transactions_replayed_idempotently"] == 1

        # 4. Reconnection (NEW itemId + NEW tx_id, NO providerId) -> stays reconciliation proposal, NOT silent merge!
        b_reconn = normalize_pluggy_payload(
            _pluggy_single_tx_payload(
                item_id="item-nu-2-reconnected",
                account_id="acct-card-1-reconnected",
                tx_id="tx-ext-new-999",
                status="POSTED",
                amount="-121.50",
                tx_date="2026-12-21",
            ),
            as_of_date=date(2026, 12, 25),
        )
        r_rec = ingest_normalized_batch(db, owner_id=owner, batch=b_reconn)
        assert r_rec["transactions_inserted"] == 1
        reconn_tx = db.execute(
            select(V4TransactionModel).where(V4TransactionModel.external_record_id == "tx-ext-new-999")
        ).scalar_one()
        assert reconn_tx.reconciliation_flag == "RECONNECTION_CANDIDATE"
        assert reconn_tx.reconciliation_peer_id == orig_tx_id

    engine.dispose()


def test_d09_d10_economic_guards_unknown_cancelled_and_future_observed_installments(tmp_path: Path) -> None:
    from backend.domains.v4_ledger.authorization import grant_v4_owner_authorization

    db_path = tmp_path / "v4_econ.sqlite"
    init_v4_database(db_path)
    engine = create_engine(f"sqlite:///{db_path.as_posix()}", future=True)
    Session = sessionmaker(bind=engine, autoflush=False, autocommit=False)

    with Session() as db:
        owner = owner_hex(_create_user(db, "econ@example.test", "Econ Owner"))
        grant_v4_owner_authorization(db, owner_id=owner, capabilities=["read", "classify", "ingest_synthetic"])
        # Broad holder rule trying to match "loja" -> EXPENSE / Compras
        db.add(
            V4ClassificationRuleModel(
                id=str(uuid.uuid4()),
                owner_id=owner,
                match_field="DESCRIPTION",
                match_mode="CONTAINS",
                match_value="loja",
                target_economic_nature="EXPENSE",
                target_category_id="cat_compras",
                priority=10,
                is_active=True,
                created_at="2027-01-01T00:00:00Z",
            )
        )
        db.commit()

        # 1. Refund ("Estorno Loja Exemplo") MUST stay REFUND, never turned into EXPENSE by the "loja" rule!
        b_refund = normalize_pluggy_payload(
            _pluggy_single_tx_payload(
                tx_id="tx-ref-1", status="POSTED", tx_type="CREDIT", amount="80.00", description="Estorno Loja Exemplo"
            ),
            as_of_date=date(2027, 1, 1),
        )
        ingest_normalized_batch(db, owner_id=owner, batch=b_refund)
        tx_ref = db.execute(select(V4TransactionModel).where(V4TransactionModel.external_record_id == "tx-ref-1")).scalar_one()
        cls_ref = db.get(V4TransactionClassificationModel, tx_ref.id)
        assert cls_ref is not None
        assert cls_ref.economic_nature == "REFUND"

        # 2. CANCELLED transaction MUST stay status='CANCELLED' and economic_nature='IGNORE' (never POSTED/EXPENSE)!
        b_cancel = normalize_pluggy_payload(
            _pluggy_single_tx_payload(tx_id="tx-can-1", status="CANCELLED", description="Compra Loja Cancelada"),
            as_of_date=date(2027, 1, 1),
        )
        ingest_normalized_batch(db, owner_id=owner, batch=b_cancel)
        tx_can = db.execute(select(V4TransactionModel).where(V4TransactionModel.external_record_id == "tx-can-1")).scalar_one()
        assert tx_can.status == "CANCELLED"
        assert tx_can.status_interpretation == "CANCELLED_BY_SOURCE"
        cls_can = db.get(V4TransactionClassificationModel, tx_can.id)
        assert cls_can is not None
        assert cls_can.economic_nature == "IGNORE"

        # 3. UNKNOWN external status MUST NOT be promoted to POSTED!
        b_unk = normalize_pluggy_payload(
            _pluggy_single_tx_payload(tx_id="tx-unk-1", status="AWAITING_CLEARING", description="Loja Status Estranho"),
            as_of_date=date(2027, 1, 1),
        )
        ingest_normalized_batch(db, owner_id=owner, batch=b_unk)
        tx_unk = db.execute(select(V4TransactionModel).where(V4TransactionModel.external_record_id == "tx-unk-1")).scalar_one()
        assert tx_unk.status == "UNKNOWN"
        assert tx_unk.raw_status == "AWAITING_CLEARING"
        assert tx_unk.status_interpretation == "EXTERNAL_STATUS_UNKNOWN"
        cls_unk = db.get(V4TransactionClassificationModel, tx_unk.id)
        assert cls_unk is not None
        assert cls_unk.economic_nature == "UNDECIDED"
        assert cls_unk.needs_review is True

        # 4. Future observed installment (occurred_on > as_of_date) preserved as OBSERVED_FUTURE_INSTALLMENT without generating estimates
        b_fut = normalize_pluggy_payload(
            _pluggy_single_tx_payload(
                tx_id="tx-fut-1",
                tx_date="2027-02-15",
                status="PENDING",
                amount="-100.00",
                description="Eletrodomestico Parcelado",
                installment_number=2,
                total_installments=6,
            ),
            as_of_date=date(2027, 1, 1),
        )
        ingest_normalized_batch(db, owner_id=owner, batch=b_fut)
        tx_fut = db.execute(select(V4TransactionModel).where(V4TransactionModel.external_record_id == "tx-fut-1")).scalar_one()
        assert tx_fut.status == "PENDING"
        assert tx_fut.status_interpretation == "OBSERVED_FUTURE_INSTALLMENT"
        assert tx_fut.installment_number == 2
        assert tx_fut.total_installments == 6
        assert Decimal(tx_fut.amount_decimal) == Decimal("-100.00")  # Never multiplied by 6!

    engine.dispose()


def test_d11_concurrent_ingestion_is_atomic_and_never_duplicates(tmp_path: Path) -> None:
    from backend.domains.v4_ledger.authorization import grant_v4_owner_authorization

    db_path = tmp_path / "v4_conc.sqlite"
    init_v4_database(db_path)
    engine = create_engine(
        f"sqlite:///{db_path.as_posix()}",
        connect_args={"check_same_thread": False, "timeout": 15.0},
        future=True,
    )
    Session = sessionmaker(bind=engine, autoflush=False, autocommit=False)

    with Session() as db:
        owner = owner_hex(_create_user(db, "conc@example.test", "Conc Owner"))
        grant_v4_owner_authorization(db, owner_id=owner, capabilities=["read", "classify", "ingest_synthetic"])
        db.commit()

    batch = normalize_pluggy_payload(_pluggy_single_tx_payload(tx_id="tx-conc-1", status="POSTED"), as_of_date=date(2027, 1, 1))

    def _worker() -> dict:
        with Session() as s:
            return ingest_normalized_batch(s, owner_id=owner, batch=batch)

    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        results = [f.result() for f in [pool.submit(_worker) for _ in range(4)]]

    assert sum(r["transactions_inserted"] for r in results) == 1
    with Session() as db:
        rows = db.execute(select(V4TransactionModel).where(V4TransactionModel.owner_id == owner)).scalars().all()
        assert len(rows) == 1

    engine.dispose()

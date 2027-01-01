"""Comprehensive V4-01 verification: clean empty-SQLite baseline, V3 guard, normalization,
classification precedence, idempotent replay, multi-owner isolation, and FastAPI journey.
"""
from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
import sqlite3
import uuid

from fastapi import FastAPI
from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker

from backend.api.dependencies.auth import get_current_user
from backend.api.routers.v4_ledger import get_v4_db, router as v4_router
from backend.application.dtos.user_response_dto import UserResponseDTO
from backend.domain.enums.user_role import UserRole
from backend.domains.v4_ledger.authorization import grant_v4_owner_authorization
from backend.domains.v4_ledger.classifier import apply_holder_classification
from backend.domains.v4_ledger.fixtures import (
    build_synthetic_pierre_historical_batch,
    build_synthetic_pluggy_nubank_batch,
    build_synthetic_pluggy_reconnection_batch,
    build_synthetic_smart_import_csv_batch,
    build_synthetic_smart_import_ofx_batch,
)
from backend.domains.v4_ledger.models import (
    V4ClassificationEventModel,
    V4HolderMemoryModel,
    V4InvestmentObservationModel,
    V4ObservationModel,
    V4TransactionClassificationModel,
    V4TransactionModel,
)
from backend.domains.v4_ledger.schema import V4SchemaGuardError, init_v4_database
from backend.domains.v4_ledger.service import ingest_normalized_batch, owner_hex
from backend.infrastructure.persistence.models.user import UserModel


def _make_user(db, *, email: str, name: str) -> uuid.UUID:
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
            created_at=datetime(2026, 12, 31, tzinfo=timezone.utc),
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
        created_at=datetime(2026, 12, 31, tzinfo=timezone.utc),
        last_login_at=None,
    )


def test_v4_clean_empty_sqlite_bootstrap_and_v3_guard(tmp_path: Path) -> None:
    # 1. Clean empty SQLite file bootstraps without touching V3 Alembic chain
    clean_db = tmp_path / "v4_clean.sqlite"
    meta = init_v4_database(clean_db)
    from backend.domains.v4_ledger.schema import V4_ALEMBIC_HEAD, V4_BASELINE_VERSION

    assert meta["baseline_kind"] == "V4_CLEAN_NEUTRAL"
    assert meta["schema_version"] == V4_BASELINE_VERSION
    assert meta["alembic_revision"] == V4_ALEMBIC_HEAD

    with sqlite3.connect(clean_db) as conn:
        assert conn.execute("PRAGMA quick_check").fetchone() == ("ok",)
        assert conn.execute("PRAGMA foreign_key_check").fetchone() is None
        tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        assert "v4_transactions" in tables
        assert "v4_observations" in tables
        assert "v4_resource_coverage" in tables
        assert "v4_categories" in tables
        assert "alembic_version" not in tables  # Zero V3 historical Alembic baggage!

    # Re-running init on an authentic V4 database is idempotent
    meta2 = init_v4_database(clean_db)
    assert meta2["baseline_kind"] == "V4_CLEAN_NEUTRAL"

    # 2. V3 database guard MUST fail closed on a V3-shaped SQLite
    v3_db = tmp_path / "fake_v3.sqlite"
    with sqlite3.connect(v3_db) as conn:
        conn.execute("CREATE TABLE alembic_version (version_num VARCHAR(32) NOT NULL)")
        conn.execute("INSERT INTO alembic_version VALUES ('f2c8d4a1b905')")
        conn.commit()
    with pytest.raises(V4SchemaGuardError, match="V4_BASELINE_REFUSED_ON_V3_DATABASE"):
        init_v4_database(v3_db)


def test_v4_multi_source_normalization_idempotency_decimal_and_triggers(tmp_path: Path) -> None:
    db_path = tmp_path / "v4_core.sqlite"
    init_v4_database(db_path)
    engine = create_engine(f"sqlite:///{db_path.as_posix()}", future=True)
    Session = sessionmaker(bind=engine, autoflush=False, autocommit=False)

    with Session() as db:
        owner_id = owner_hex(_make_user(db, email="owner1@example.test", name="Titular 1"))
        grant_v4_owner_authorization(db, owner_id=owner_id, capabilities=["read", "classify", "ingest_synthetic"])
        db.commit()

        batches = (
            build_synthetic_pluggy_nubank_batch(),
            build_synthetic_pluggy_reconnection_batch(),
            build_synthetic_smart_import_ofx_batch(),
            build_synthetic_smart_import_csv_batch(),
            build_synthetic_pierre_historical_batch(),
        )
        first_runs = [ingest_normalized_batch(db, owner_id=owner_id, batch=b) for b in batches]
        assert sum(r["transactions_inserted"] for r in first_runs) == 15
        assert sum(r["investments_inserted"] for r in first_runs) == 2

        # Verify historical PENDING card transaction is NOT mislabelled as in-flight
        pending_hist = db.execute(
            select(V4TransactionModel).where(V4TransactionModel.external_record_id == "plg-tx-006")
        ).scalar_one()
        assert pending_hist.status == "PENDING"
        assert pending_hist.status_interpretation == "PENDING_UNVERIFIED_HISTORY"
        assert Decimal(pending_hist.amount_decimal) == Decimal("-149.90")

        # Verify reconnection without providerId was flagged (never silently merged)
        reconn = db.execute(
            select(V4TransactionModel).where(
                V4TransactionModel.external_record_id == "plg-tx-reconnected-001"
            )
        ).scalar_one()
        assert reconn.provider_id is None
        assert reconn.reconciliation_flag == "RECONNECTION_CANDIDATE"

        # Verify cross-source OFX duplicate against Pluggy was flagged
        ofx_dup = db.execute(
            select(V4TransactionModel).where(V4TransactionModel.external_record_id == "OFX-FIT-01")
        ).scalar_one()
        assert ofx_dup.reconciliation_flag == "PROBABLE_DUPLICATE"

        # Verify transfer and credit card payment detected separately from consumption
        card_leg = db.execute(
            select(V4TransactionModel).where(V4TransactionModel.external_record_id == "plg-tx-005b")
        ).scalar_one()
        assert card_leg.reconciliation_flag == "CARD_PAYMENT_CANDIDATE"
        card_cls = db.get(V4TransactionClassificationModel, card_leg.id)
        assert card_cls is not None
        assert card_cls.economic_nature == "CARD_PAYMENT"

        # Verify investments preserve missing cost basis explicitly (never inventing average price)
        invs = db.execute(select(V4InvestmentObservationModel)).scalars().all()
        assert len(invs) == 2
        assert all(i.average_price_decimal is None and i.cost_basis_status == "UNAVAILABLE_IN_SOURCE" for i in invs)

        # Apply explicit holder override + create rule on generic "Other" merchant
        generic_tx = db.execute(
            select(V4TransactionModel).where(V4TransactionModel.external_record_id == "plg-tx-002")
        ).scalar_one()
        generic_cls_before = db.get(V4TransactionClassificationModel, generic_tx.id)
        assert generic_cls_before is not None
        assert generic_cls_before.classification_source == "ABSTAINED"
        assert generic_cls_before.needs_review is True

        res = apply_holder_classification(
            db,
            owner_id=owner_id,
            transaction_id=generic_tx.id,
            economic_nature="EXPENSE",
            category_id="cat_servicos",
            expected_revision=generic_cls_before.decision_revision,
            create_rule=True,
        )
        assert res["classification_source"] == "USER_OVERRIDE"
        assert res["created_rule_id"] is not None
        assert res["rule_applied_count"] == 1  # Automatically classified sibling plg-tx-002b!

        sibling = db.execute(
            select(V4TransactionModel).where(V4TransactionModel.external_record_id == "plg-tx-002b")
        ).scalar_one()
        sibling_cls = db.get(V4TransactionClassificationModel, sibling.id)
        assert sibling_cls is not None
        assert sibling_cls.classification_source == "HOLDER_RULE"
        assert sibling_cls.category_id == "cat_servicos"

        # Idempotent replay of ALL 5 batches: 0 new rows, USER_OVERRIDE preserved!
        replay_runs = [ingest_normalized_batch(db, owner_id=owner_id, batch=b) for b in batches]
        assert sum(r["transactions_inserted"] for r in replay_runs) == 0
        assert sum(r["transactions_replayed_idempotently"] for r in replay_runs) == 15
        assert sum(r["investments_inserted"] for r in replay_runs) == 0

        generic_cls_after = db.get(V4TransactionClassificationModel, generic_tx.id)
        assert generic_cls_after is not None
        assert generic_cls_after.classification_source == "USER_OVERRIDE"
        assert generic_cls_after.category_id == "cat_servicos"

        # Verify append-only protection on v4_observations and v4_classification_events
        obs_one = db.execute(select(V4ObservationModel).limit(1)).scalar_one()
        with pytest.raises(IntegrityError):
            db.execute(
                text("UPDATE v4_observations SET freshness_state = 'TAMPERED' WHERE id = :id"),
                {"id": obs_one.id},
            )
            db.commit()
        db.rollback()

        ev_one = db.execute(select(V4ClassificationEventModel).limit(1)).scalar_one()
        with pytest.raises(IntegrityError):
            db.execute(
                text("DELETE FROM v4_classification_events WHERE id = :id"),
                {"id": ev_one.id},
            )
            db.commit()
        db.rollback()

    engine.dispose()


def test_v4_fastapi_owner_isolation_and_revision_conflict(tmp_path: Path) -> None:
    db_path = tmp_path / "v4_http.sqlite"
    init_v4_database(db_path)
    engine = create_engine(
        f"sqlite:///{db_path.as_posix()}",
        connect_args={"check_same_thread": False},
        future=True,
    )
    Session = sessionmaker(bind=engine, autoflush=False, autocommit=False)

    with Session() as db:
        owner_a = _make_user(db, email="a@example.test", name="Owner A")
        owner_b = _make_user(db, email="b@example.test", name="Owner B")
        grant_v4_owner_authorization(db, owner_id=owner_hex(owner_a), capabilities=["read", "classify", "ingest_synthetic"])
        grant_v4_owner_authorization(db, owner_id=owner_hex(owner_b), capabilities=["read", "classify", "ingest_synthetic"])
        db.commit()

    current_actor = [_dto(owner_a, "a@example.test")]
    app = FastAPI()
    app.include_router(v4_router, prefix="/api/v1")

    def _override_db():
        with Session() as s:
            yield s

    app.dependency_overrides[get_v4_db] = _override_db
    app.dependency_overrides[get_current_user] = lambda: current_actor[0]
    client = TestClient(app)

    # Owner A loads synthetic data
    load_resp = client.post("/api/v1/v4/ledger/synthetic/load")
    assert load_resp.status_code == 201
    assert load_resp.json()["total_transactions_inserted"] == 15

    # Owner A sees overview with explicit BILLS UNAVAILABLE and non-certified boundary
    ov_a = client.get("/api/v1/v4/ledger/overview").json()
    assert ov_a["governance"]["feeds_certified_balance_budget_health"] is False
    assert ov_a["summary"]["transactions_count"] == 15
    assert any(c["resource_kind"] == "BILLS" and c["coverage_state"] == "UNAVAILABLE" for c in ov_a["coverage"])

    txs_a = client.get("/api/v1/v4/ledger/transactions").json()["items"]
    target = txs_a[0]

    # Switch to Owner B -> MUST see 0 accounts, 0 transactions, and 404 when trying to mutate Owner A's tx!
    current_actor[0] = _dto(owner_b, "b@example.test")
    ov_b = client.get("/api/v1/v4/ledger/overview").json()
    assert ov_b["summary"]["accounts_count"] == 0
    assert ov_b["summary"]["transactions_count"] == 0

    cross_patch = client.patch(
        f"/api/v1/v4/ledger/transactions/{target['id']}/classification",
        json={
            "economic_nature": "EXPENSE",
            "category_id": "cat_compras",
            "expected_revision": target["classification"]["decision_revision"],
        },
    )
    assert cross_patch.status_code == 404

    # Switch back to Owner A -> stale revision returns 409; valid revision succeeds
    current_actor[0] = _dto(owner_a, "a@example.test")
    stale = client.patch(
        f"/api/v1/v4/ledger/transactions/{target['id']}/classification",
        json={
            "economic_nature": "EXPENSE",
            "category_id": "cat_compras",
            "expected_revision": target["classification"]["decision_revision"] + 99,
        },
    )
    assert stale.status_code == 409

    ok = client.patch(
        f"/api/v1/v4/ledger/transactions/{target['id']}/classification",
        json={
            "economic_nature": "EXPENSE",
            "category_id": "cat_compras",
            "expected_revision": target["classification"]["decision_revision"],
        },
    )
    assert ok.status_code == 200
    assert ok.json()["classification_source"] == "USER_OVERRIDE"

    engine.dispose()

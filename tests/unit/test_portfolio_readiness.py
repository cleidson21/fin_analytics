"""10.5-B readiness remains diagnostic even with source values present."""
from datetime import date, datetime
from decimal import Decimal
from uuid import uuid4

import pytest
from sqlalchemy import create_engine
from sqlalchemy import event
from sqlalchemy.orm import Session

from backend.application.services.portfolio_readiness import read_portfolio_readiness
from backend.application.services.observed_composition_read import read_observed_composition
from backend.application.services.owned_asset_detail import (
    OwnedAssetScopeUnavailable, list_owned_asset_details,
)
from backend.database.base import Base
from backend.domain.enums.provider_type import ProviderType
from backend.domain.enums.user_role import UserRole
from backend.infrastructure.persistence.models.sync_log import SyncLogModel, SyncStatus
from backend.infrastructure.persistence.models.user import UserModel
from backend.infrastructure.persistence.models.wealth.asset import AssetModel
from backend.infrastructure.persistence.models.wealth.portfolio_snapshot import PortfolioSnapshotModel
from backend.infrastructure.persistence.models.wealth.position_snapshot import PositionSnapshotModel


@pytest.fixture
def portfolio():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine, tables=[UserModel.__table__, SyncLogModel.__table__,
                                          AssetModel.__table__, PortfolioSnapshotModel.__table__,
                                          PositionSnapshotModel.__table__])
    owner = uuid4()
    with Session(engine) as db:
        db.add(UserModel(id=owner, email="synthetic-readiness@example.test", name="Synthetic",
                         hashed_password="unusable", is_active=True, is_verified=True,
                         role=UserRole.VIEWER, created_at=datetime(2026, 10, 1)))
        db.commit()
        yield db, owner
    engine.dispose()


def _aggregate(db, owner, month="2026-10"):
    db.add(SyncLogModel(id="evolution-run", user_id=str(owner), provider=ProviderType.MYPROFIT_EVOLUCAO,
                        status=SyncStatus.SUCCESS, start_time=datetime(2026, 10, 1),
                        end_time=datetime(2026, 10, 1)))
    db.add(PortfolioSnapshotModel(account_id="synthetic-scope", reference_month=month,
                                  patrimonio=Decimal("1000.00"), source_type=ProviderType.MYPROFIT_EVOLUCAO.value,
                                  run_id="evolution-run", created_at=datetime(2026, 10, 1),
                                  updated_at=datetime(2026, 10, 1)))
    db.commit()


def _position(db, owner, *, run_owner=None, value="250.00", reference_date="2026-10-01"):
    db.add(SyncLogModel(id="assets-run", user_id=str(run_owner or owner), provider=ProviderType.MYPROFIT_ATIVOS,
                        status=SyncStatus.SUCCESS, start_time=datetime(2026, 10, 1),
                        end_time=datetime(2026, 10, 1)))
    asset = AssetModel(ticker="SYNTH3", asset_class="STOCK", currency="BRL", source="MYPROFIT_IMPORT")
    db.add(asset)
    db.flush()
    db.add(PositionSnapshotModel(account_id="synthetic-scope", asset_id=asset.id,
                                 reference_date=reference_date, quantity=Decimal("2"),
                                 current_value=Decimal(value) if value is not None else None,
                                 source_type=ProviderType.MYPROFIT_ATIVOS.value, run_id="assets-run"))
    db.commit()
    return asset.id


def test_no_aggregate_and_no_positions_remain_unavailable(portfolio):
    db, owner = portfolio
    result = read_portfolio_readiness(db, owner, date(2026, 10, 10))
    assert result["state"] == "BLOCKED"
    assert result["aggregate_observation"] is None
    assert result["certified_position_total_brl"] is None
    assert result["reasons"] == ["NO_ELIGIBLE_AGGREGATE"]


def test_source_observed_composition_uses_only_proven_file_values(portfolio):
    db, owner = portfolio
    asset_id = _position(db, owner, value=None)
    run = db.get(SyncLogModel, "assets-run")
    run.provider_metadata = {
        "source_sha256": "a" * 64, "confirmed_account_id": "synthetic-scope",
        "confirmed_reference_date": "2026-10-01", "declarations": {"export_scope": "partial fixture"},
        "staging_rows": [{"ticker": "SYNTH3", "quantity": "2", "total_atual": "250.25",
                          "moeda_apresentacao_fonte": "BRL", "source_line_no": 2}],
    }
    db.commit()
    observed = read_observed_composition(db, owner, date(2026, 10, 10))
    assert observed["state"] == "AVAILABLE"
    assert observed["observed_subtotal"] == "250.25"
    assert observed["top_positions"][0]["asset_id"] == asset_id
    assert observed["top_positions"][0]["share_percent"] == "100"
    assert observed["certified_10_5_b"] is False
    assert db.get(PositionSnapshotModel, db.query(PositionSnapshotModel.id).scalar()).current_value is None
    run.provider_metadata = {**run.provider_metadata, "staging_rows": [{
        **run.provider_metadata["staging_rows"][0], "moeda_apresentacao_fonte": None}]}
    db.commit()
    empty = read_observed_composition(db, owner, date(2026, 10, 10))
    assert empty["reason"] == "NO_ELIGIBLE_SOURCE_VALUES"
    assert empty["coverage"] == {"included": 0, "source_rows": 1, "excluded": 1}


def test_source_observed_composition_does_not_admit_other_owners_run(portfolio):
    db, owner = portfolio
    _position(db, owner, run_owner=uuid4(), value=None)
    run = db.get(SyncLogModel, "assets-run")
    run.provider_metadata = {
        "source_sha256": "a" * 64,
        "confirmed_account_id": "synthetic-scope",
        "confirmed_reference_date": "2026-10-01",
        "staging_rows": [{"ticker": "SYNTH3", "quantity": "2", "total_atual": "250.25",
                          "moeda_apresentacao_fonte": "BRL", "source_line_no": 2}],
    }
    db.commit()
    result = read_observed_composition(db, owner, date(2026, 10, 10))
    assert result["state"] == "UNAVAILABLE"
    assert result["reason"] == "NO_CONFIRMED_SOURCE_SNAPSHOT"


def test_aggregate_and_value_present_do_not_certify_portfolio(portfolio):
    db, owner = portfolio
    _aggregate(db, owner)
    without_positions = read_portfolio_readiness(db, owner, date(2026, 10, 10))
    assert without_positions["positions"]["coverage"] == "NO_POSITIONS"
    _position(db, owner)
    result = read_portfolio_readiness(db, owner, date(2026, 10, 10))
    assert result["state"] == "EVIDENCE_REQUIRED"
    assert result["aggregate_observation"]["value_brl"] == "1000.00"
    assert result["positions"]["value_present_count"] == 1
    assert result["certified_position_total_brl"] is None
    assert result["certified_composition_available"] is False
    assert "CUSTODY_NOT_CERTIFIED" in result["reasons"]
    assert "UNIVERSE_NOT_RECONCILED" in result["reasons"]


def test_foreign_position_run_fails_closed_without_position_counts(portfolio):
    db, owner = portfolio
    _aggregate(db, owner)
    _position(db, owner, run_owner=uuid4())
    result = read_portfolio_readiness(db, owner, date(2026, 10, 10))
    assert result["state"] == "BLOCKED"
    assert result["positions"] is None
    assert result["reasons"] == ["POSITION_PROVENANCE_INVALID"]


def test_missing_value_and_mismatched_period_are_explicit(portfolio):
    db, owner = portfolio
    _aggregate(db, owner, month="2026-09")
    _position(db, owner, value=None)
    result = read_portfolio_readiness(db, owner, date(2026, 10, 10))
    assert result["positions"]["snapshot_count"] == 1
    assert result["positions"]["value_present_count"] == 0
    assert "POSITION_VALUES_MISSING" in result["reasons"]
    assert "AGGREGATE_POSITION_PERIOD_MISMATCH" in result["reasons"]
    assert result["certified_position_total_brl"] is None


def test_owned_asset_id_is_stable_and_product_label_is_not_a_ticker(portfolio):
    db, owner = portfolio
    _aggregate(db, owner)
    fii_id = _position(db, owner)
    fii = db.get(AssetModel, fii_id)
    fii.ticker = "KNCR11"
    fii.asset_class = "FII"
    product = AssetModel(ticker="RDB Pós 100% CDI", asset_class="FIXED_INCOME",
                         source="MYPROFIT_IMPORT")
    db.add(product)
    db.flush()
    db.add(PositionSnapshotModel(account_id="synthetic-scope", asset_id=product.id,
                                 reference_date="2026-10-01", quantity=Decimal("1"),
                                 avg_price=None, current_value=None,
                                 source_type=ProviderType.MYPROFIT_ATIVOS.value, run_id="assets-run"))
    db.commit()
    listing = list_owned_asset_details(db, owner, date(2026, 10, 10))
    narrowed = list_owned_asset_details(db, owner, date(2026, 10, 10), product.id)
    assert [item["identity"]["asset_id"] for item in narrowed["items"]] == [product.id]
    by_id = {row["identity"]["asset_id"]: row for row in listing["items"]}
    assert listing["state"] == "OBSERVED_NOT_CERTIFIED"
    assert by_id[fii_id]["identity"]["reported_symbol"] == "KNCR11"
    assert by_id[fii_id]["identity"]["public_identity_state"] == "UNVERIFIED"
    assert by_id[fii_id]["position"]["reported_current_value"] == "250.00"
    assert by_id[product.id]["identity"]["reported_symbol"] is None
    assert by_id[product.id]["identity"]["source_label"] == "RDB Pós 100% CDI"
    assert by_id[product.id]["position"]["reported_current_value"] is None
    assert all(row["position"]["native_currency"] is None for row in listing["items"])


def test_owned_asset_detail_refuses_missing_or_foreign_scope(portfolio):
    db, owner = portfolio
    with pytest.raises(OwnedAssetScopeUnavailable):
        list_owned_asset_details(db, owner, date(2026, 10, 10))
    _aggregate(db, owner)
    _position(db, owner, run_owner=uuid4())
    with pytest.raises(OwnedAssetScopeUnavailable):
        list_owned_asset_details(db, owner, date(2026, 10, 10))


def test_owned_asset_detail_uses_one_scope_resolution_and_sql_identity_filter(portfolio):
    db, owner = portfolio
    _aggregate(db, owner)
    asset_id = _position(db, owner)
    statements = []

    def collect(_connection, _cursor, statement, _parameters, _context, _executemany):
        statements.append(statement)

    event.listen(db.bind, "before_cursor_execute", collect)
    try:
        result = list_owned_asset_details(db, owner, date(2026, 10, 10), asset_id)
    finally:
        event.remove(db.bind, "before_cursor_execute", collect)
    assert len(result["items"]) == 1
    assert sum("FROM portfolio_snapshots" in query for query in statements) == 1
    assert any("position_snapshots.asset_id = ?" in query for query in statements)

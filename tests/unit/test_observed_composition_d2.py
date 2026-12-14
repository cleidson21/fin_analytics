"""D2 source totals remain separate from certified position valuation."""
from datetime import date, datetime, timezone
from decimal import Decimal
from uuid import uuid4

import sqlalchemy as sa
from sqlalchemy.orm import Session

from backend.application.services.observed_composition_read import read_observed_composition
from backend.domain.enums.provider_type import ProviderType
from backend.infrastructure.persistence.models.sync_log import SyncLogModel, SyncStatus
from backend.infrastructure.persistence.models.wealth.asset import AssetModel
from backend.infrastructure.persistence.models.wealth.position_snapshot import PositionSnapshotModel
from tests.unit.test_myprofit_evidence_link import _migrated_synthetic_db


def test_observed_composition_uses_confirmed_source_total_without_cost_proxy(tmp_path, monkeypatch):
    path, owner, _, _ = _migrated_synthetic_db(tmp_path, monkeypatch)
    engine = sa.create_engine(f"sqlite:///{path.as_posix()}")
    now = datetime.now(timezone.utc)
    run_id = str(uuid4())
    rows = []
    with Session(engine) as db:
        for line, (ticker, asset_class, value) in enumerate(
                [("SYN3", "STOCK", "120.00"), ("SYNF11", "FII", "80.00")], start=2):
            asset = db.query(AssetModel).filter_by(ticker=ticker).one_or_none()
            if asset is None:
                asset = AssetModel(id=str(uuid4()), ticker=ticker, name=ticker,
                    asset_class=asset_class, currency="BRL", source="TEST",
                    is_active=1, created_at=now, updated_at=now)
                db.add(asset)
                db.flush()
            db.add(PositionSnapshotModel(id=str(uuid4()), account_id="synthetic-portfolio",
                asset_id=asset.id, reference_date="2024-01-31", quantity=Decimal("2"),
                avg_price=Decimal("1"), current_value=None, run_id=run_id,
                source_type="MYPROFIT_ATIVOS", created_at=now, updated_at=now))
            rows.append({"source_line_no": line, "ticker": ticker, "quantity": "2",
                         "total_atual": value, "moeda_apresentacao_fonte": "BRL"})
        db.add(SyncLogModel(id=run_id, user_id=str(owner), provider=ProviderType.MYPROFIT_ATIVOS,
            status=SyncStatus.SUCCESS, provider_metadata={"source_sha256": "a" * 64,
                "confirmed_reference_date": "2024-01-31",
                "confirmed_account_id": "synthetic-portfolio", "staging_rows": rows,
                "declarations": {"export_scope": "Synthetic"}}, start_time=now))
        db.commit()
        result = read_observed_composition(db, owner, date(2024, 1, 31), top_n=2)
        assert result["state"] == "AVAILABLE"
        assert result["observed_subtotal"] == "200.00"
        assert result["coverage"] == {"included": 2, "source_rows": 2, "excluded": 0}
        assert result["top_positions"][0]["value"] == "120.00"
        assert result["top5_concentration_percent"] == "100"
        assert result["certified_10_5_b"] is False
        assert db.query(PositionSnapshotModel).filter_by(run_id=run_id).first().current_value is None
    engine.dispose()


def test_top5_uses_only_homogeneous_covered_subtotal(tmp_path, monkeypatch):
    path, owner, _, _ = _migrated_synthetic_db(tmp_path, monkeypatch)
    engine = sa.create_engine(f"sqlite:///{path.as_posix()}")
    now = datetime.now(timezone.utc)
    run_id = str(uuid4())
    rows = []
    with Session(engine) as db:
        for line, amount in enumerate(("6", "5", "4", "3", "2", "1"), start=2):
            asset = AssetModel(id=str(uuid4()), ticker=f"TOP{line}", name=f"TOP{line}",
                asset_class="STOCK", currency="BRL", source="TEST", is_active=1,
                created_at=now, updated_at=now)
            db.add(asset)
            db.flush()
            db.add(PositionSnapshotModel(id=str(uuid4()), account_id="synthetic-portfolio",
                asset_id=asset.id, reference_date="2024-01-31", quantity=Decimal("1"),
                avg_price=Decimal("100"), current_value=None, run_id=run_id,
                source_type="MYPROFIT_ATIVOS", created_at=now, updated_at=now))
            rows.append({"source_line_no": line, "ticker": asset.ticker,
                         "quantity": "1", "total_atual": amount,
                         "moeda_apresentacao_fonte": "BRL"})
        db.add(SyncLogModel(id=run_id, user_id=str(owner), provider=ProviderType.MYPROFIT_ATIVOS,
            status=SyncStatus.SUCCESS, provider_metadata={"source_sha256": "b" * 64,
                "confirmed_reference_date": "2024-01-31", "confirmed_account_id": "synthetic-portfolio",
                "staging_rows": rows}, start_time=now))
        db.commit()
        result = read_observed_composition(db, owner, date(2024, 1, 31))
        assert result["observed_subtotal"] == "21"
        assert result["denominator"] == "COVERED_SOURCE_ROWS_ONLY"
        assert Decimal(result["top5_concentration_percent"]) == Decimal(20) * 100 / Decimal(21)
    engine.dispose()

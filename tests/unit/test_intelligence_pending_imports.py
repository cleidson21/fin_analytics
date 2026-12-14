"""Pending MyProfit runs accept both stored UUID spellings, without cross-owner reads."""
from datetime import datetime, timezone
from uuid import uuid4

import sqlalchemy as sa
from sqlalchemy.orm import Session

from backend.api.routers.intelligence import _pending_myprofit_imports
from backend.domain.enums.provider_type import ProviderType
from backend.infrastructure.persistence.models.sync_log import SyncLogModel, SyncStatus
from tests.unit.test_myprofit_evidence_link import _migrated_synthetic_db


def test_pending_imports_include_all_myprofit_types_and_uuid_spellings(tmp_path, monkeypatch):
    path, owner, _, _ = _migrated_synthetic_db(tmp_path, monkeypatch)
    engine = sa.create_engine(f"sqlite:///{path.as_posix()}")
    now = datetime.now(timezone.utc)
    with Session(engine) as db:
        for user_id, provider in ((str(owner), ProviderType.MYPROFIT_PROVENTOS),
                                  (owner.hex, ProviderType.MYPROFIT_EVOLUCAO),
                                  (str(owner), ProviderType.MYPROFIT_ATIVOS),
                                  (str(uuid4()), ProviderType.MYPROFIT_EVOLUCAO),
                                  (str(owner), ProviderType.PIERRE)):
            db.add(SyncLogModel(id=str(uuid4()), user_id=user_id, provider=provider,
                status=SyncStatus.RUNNING, provider_metadata={}, start_time=now))
        db.commit()
        rows = _pending_myprofit_imports(db, owner)
        assert len(rows) == 3
        assert {row.provider for row in rows} == {
            ProviderType.MYPROFIT_ATIVOS, ProviderType.MYPROFIT_EVOLUCAO,
            ProviderType.MYPROFIT_PROVENTOS}
    engine.dispose()

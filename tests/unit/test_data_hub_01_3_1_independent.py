"""Independent disposable OPS checks for the official Data Hub revision."""
from __future__ import annotations

from alembic import command
from alembic.config import Config
import pytest
from uuid import uuid4

from backend.core.config import settings
from scripts import guarded_migration_db as ops
from tests.support.data_hub_chain import (
    ACCOUNT_BANK, build_env, confirm_run, create_link, ofx_txn, ofx_xml, stage_run,
)


def test_backup_restore_and_downgrade_guard_preserve_admitted_evidence(tmp_path, monkeypatch):
    env = build_env(tmp_path)
    client = env["client"]
    link = create_link(client, ACCOUNT_BANK)
    staged = stage_run(client, link, ofx_xml(ofx_txn("DH-OPS-1", "20260312", "-10.25", "Synthetic")))
    confirmed = confirm_run(client, staged, "dh-ops-replay")
    assert confirmed["admitted_count"] == 1

    origin = env["path"]
    env["engine"].dispose()
    before = ops.snapshot(origin)
    backup = tmp_path / "backup.sqlite"
    restored = tmp_path / "restored.sqlite"
    receipt = ops.backup(origin, backup)
    assert receipt["snapshot"] == before
    ops.backup(backup, restored)
    assert ops.snapshot(restored) == before

    monkeypatch.setattr(settings, "DATABASE_URL", f"sqlite+aiosqlite:///{restored.as_posix()}")
    with pytest.raises(RuntimeError, match="Downgrade would discard persisted Data Hub records"):
        command.downgrade(Config("alembic.ini"), "e4b6a2c9d713")
    assert ops.snapshot(restored) == before
    assert ops.snapshot(origin) == before


def test_observed_reads_are_owner_scoped_and_keep_ledger_authority_separate(tmp_path):
    env = build_env(tmp_path)
    client = env["client"]
    link = create_link(client, ACCOUNT_BANK)
    staged = stage_run(client, link, ofx_xml(ofx_txn("DH-READ-1", "20260312", "-10.25", "Synthetic")))
    assert confirm_run(client, staged, "dh-read-idem")["ledger_writes_performed"] == 0

    listing = client.get("/api/v1/governance/data-hub/observed-entries", params={"limit": 1})
    summary = client.get("/api/v1/governance/data-hub/observed-summary")
    assert listing.status_code == summary.status_code == 200
    assert listing.json()["total"] == 1
    assert listing.json()["items"][0]["in_certified_ledger"] is False
    assert summary.json()["used_by_budget_or_balance_engines"] is False
    assert client.get("/api/v1/governance/data-hub/observed-entries", params={"limit": 0}).status_code == 422

    env["set_actor"](uuid4())
    for path in ("observed-entries", "observed-summary"):
        denied = client.get(f"/api/v1/governance/data-hub/{path}")
        assert denied.status_code == 403
        assert denied.json()["detail"]["code"] == "DATA_HUB_OWNER_SCOPE_DENIED"
    env["engine"].dispose()

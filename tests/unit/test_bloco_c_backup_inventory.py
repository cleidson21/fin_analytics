"""Only explicitly recognized OPS backups may be listed, without paths."""

import hashlib
import sqlite3

from backend.application.services.backup_inventory import list_ops_backups


def test_inventory_verifies_known_backup_and_ignores_other_files(tmp_path):
    root = tmp_path / "migration_backups"
    session = root / ("20261208T120000Z-" + "a" * 32)
    session.mkdir(parents=True)
    database = session / "before.db"
    with sqlite3.connect(database) as db:
        db.execute("CREATE TABLE alembic_version (version_num TEXT NOT NULL)")
        db.execute("INSERT INTO alembic_version VALUES ('9f3c7d21a6b4')")
    (root / "unrelated-folder").mkdir()
    (root / "unrelated-folder" / "before.db").write_bytes(b"private")
    result = list_ops_backups(root)
    assert len(result["items"]) == 1
    item = result["items"][0]
    assert item["id"] == session.name
    assert item["schema_version"] == "9f3c7d21a6b4"
    assert item["quick_check"] == "ok"
    assert item["sha256"] == hashlib.sha256(database.read_bytes()).hexdigest()
    assert item["state"] == "VERIFIED_QUICK_CHECK"
    assert result["paths_disclosed"] is False
    assert str(tmp_path) not in str(result)


def test_inventory_does_not_call_missing_backup_verified(tmp_path):
    root = tmp_path / "migration_backups"
    session = root / ("20261208T120000Z-" + "a" * 32)
    session.mkdir(parents=True)
    result = list_ops_backups(root)
    assert result["state"] == "PARTIAL"
    assert result["items"][0]["state"] == "UNAVAILABLE"
    assert result["items"][0]["sha256"] is None

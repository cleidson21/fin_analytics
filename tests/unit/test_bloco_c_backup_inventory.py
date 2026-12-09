"""Only explicitly recognized OPS backups may be listed, without paths."""

import hashlib
import sqlite3
from pathlib import Path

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
    assert item["hash_status"] == "NOT_COMPARED_WITH_RECORDED_DIGEST"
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


def test_inventory_missing_directory_and_inaccessible_file(tmp_path, monkeypatch):
    root = tmp_path / "migration_backups"
    assert list_ops_backups(root)["state"] == "NO_RECOGNIZED_BACKUPS"
    session = root / ("20261208T120000Z-" + "b" * 32)
    session.mkdir(parents=True)
    backup = session / "before.db"
    backup.write_bytes(b"synthetic")
    original_open = Path.open

    def denied_open(path, *args, **kwargs):
        if path == backup:
            raise PermissionError("synthetic denied")
        return original_open(path, *args, **kwargs)

    monkeypatch.setattr(Path, "open", denied_open)
    result = list_ops_backups(root)
    assert result["state"] == "PARTIAL"
    assert result["items"][0]["state"] == "UNAVAILABLE"
    assert result["items"][0]["sha256"] is None
    assert str(tmp_path) not in str(result)


def test_inventory_reports_missing_schema_without_claiming_verified_backup(tmp_path):
    root = tmp_path / "migration_backups"
    session = root / ("20261208T120000Z-" + "c" * 32)
    session.mkdir(parents=True)
    with sqlite3.connect(session / "before.db") as db:
        db.execute("CREATE TABLE synthetic (id INTEGER)")
    result = list_ops_backups(root)
    assert result["state"] == "PARTIAL"
    assert result["items"][0]["state"] == "SCHEMA_UNAVAILABLE"
    assert result["items"][0]["quick_check"] == "ok"


def test_inventory_unreadable_sqlite_does_not_claim_quick_check(tmp_path):
    root = tmp_path / "migration_backups"
    session = root / ("20261208T120000Z-" + "d" * 32)
    session.mkdir(parents=True)
    (session / "before.db").write_bytes(b"invalid sqlite contents")
    result = list_ops_backups(root)
    assert result["state"] == "PARTIAL"
    assert result["items"][0]["state"] == "UNAVAILABLE"
    assert result["items"][0]["quick_check"] is None


def test_inventory_failed_quick_check_is_not_available(tmp_path, monkeypatch):
    root = tmp_path / "migration_backups"
    session = root / ("20261208T120000Z-" + "e" * 32)
    session.mkdir(parents=True)
    (session / "before.db").write_bytes(b"synthetic backup bytes")

    class Result:
        def __init__(self, value):
            self.value = value

        def fetchone(self):
            return (self.value,)

    class CheckFailure:
        def __enter__(self):
            return self

        def __exit__(self, *_):
            return False

        def execute(self, sql):
            return Result("corrupt") if sql.startswith("PRAGMA") else Result("9f3c7d21a6b4")

    monkeypatch.setattr("backend.application.services.backup_inventory.sqlite3.connect",
                        lambda *_args, **_kwargs: CheckFailure())
    result = list_ops_backups(root)
    assert result["state"] == "PARTIAL"
    assert result["items"][0]["state"] == "CHECK_FAILED"
    assert result["items"][0]["quick_check"] == "corrupt"

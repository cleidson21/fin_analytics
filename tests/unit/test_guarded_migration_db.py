import sqlite3
import os
import subprocess
import sys
from pathlib import Path

import pytest

from scripts.guarded_migration_db import backup, chain, compare, exclusive, snapshot


def _database(path):
    with sqlite3.connect(path) as db:
        db.execute("CREATE TABLE alembic_version(version_num TEXT NOT NULL)")
        db.execute("INSERT INTO alembic_version VALUES ('base')")
        db.execute("CREATE TABLE private_transactions(id INTEGER PRIMARY KEY, amount TEXT NOT NULL)")
        db.execute("INSERT INTO private_transactions VALUES (1, '123.45')")
        db.execute("PRAGMA journal_mode=WAL")


def test_wal_backup_restore_and_additive_comparison(tmp_path):
    origin = tmp_path / "origin.db"
    restored = tmp_path / "restored.db"
    _database(origin)
    result = backup(origin, restored)
    assert result["snapshot"]["integrity"] == ["ok"]
    assert result["snapshot"]["tables"]["private_transactions"]["rows"] == 1
    assert len(result["sha256"]) == 64
    with sqlite3.connect(restored) as db:
        db.execute("ALTER TABLE private_transactions ADD COLUMN note TEXT")
        db.execute("CREATE TABLE new_metadata(id INTEGER)")
    assert compare(origin, restored)["original_columns_and_rows_preserved"] is True
    assert exclusive(origin)["exclusive_access"] == "OBSERVED_AT_CHECK_TIME"
    with sqlite3.connect(restored) as db:
        db.execute("UPDATE private_transactions SET amount='999' WHERE id=1")
    with pytest.raises(RuntimeError, match="logical rows changed"):
        compare(origin, restored)


def test_exclusive_probe_rejects_active_writer(tmp_path):
    origin = tmp_path / "writer.db"
    _database(origin)
    with sqlite3.connect(origin) as writer:
        writer.execute("BEGIN IMMEDIATE")
        writer.execute("UPDATE private_transactions SET amount='1' WHERE id=1")
        with pytest.raises(sqlite3.OperationalError):
            exclusive(origin)
    assert snapshot(origin)["integrity"] == ["ok"]


def test_backup_failure_preserves_origin(tmp_path):
    origin = tmp_path / "origin.db"
    target = tmp_path / "already-there.db"
    _database(origin)
    target.write_bytes(b"existing private artifact")
    before = snapshot(origin)
    with pytest.raises(FileExistsError):
        backup(origin, target)
    assert target.read_bytes() == b"existing private artifact"
    assert snapshot(origin) == before


def test_backend_startup_aborts_while_maintenance_marker_exists(tmp_path):
    marker = tmp_path / "FinAnalytics" / "migration_maintenance.lock"
    marker.parent.mkdir()
    marker.write_text("synthetic test")
    environment = os.environ.copy()
    environment["LOCALAPPDATA"] = str(tmp_path)
    environment["PYTHONPATH"] = str(Path(__file__).resolve().parents[2])
    environment["JWT_SECRET"] = "synthetic-maintenance-test-only"
    result = subprocess.run([sys.executable, "-c", "import backend.main"],
                            cwd=tmp_path, env=environment,
                            capture_output=True, text=True, timeout=15)
    assert result.returncode != 0
    assert "Migration maintenance is active" in result.stderr


def test_launcher_rejects_repeated_restart_attempts_during_maintenance(tmp_path):
    """An automatic supervisor cannot reopen a writer while the lock exists."""
    marker = tmp_path / "FinAnalytics" / "migration_maintenance.lock"
    marker.parent.mkdir()
    marker.write_text("isolated maintenance window")
    environment = os.environ.copy()
    environment["LOCALAPPDATA"] = str(tmp_path)
    environment["FINANALYTICS_PYTHON"] = sys.executable
    launcher = Path(__file__).resolve().parents[2] / "scripts" / "start_dev.ps1"
    for _ in range(3):
        result = subprocess.run(
            ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(launcher)],
            cwd=launcher.parent.parent,
            env=environment,
            capture_output=True,
            text=True,
            timeout=20,
        )
        assert result.returncode != 0
        assert "maintenance" in (result.stdout + result.stderr).lower()
        assert marker.exists()


def test_chain_only_accepts_direct_successor(tmp_path):
    path = tmp_path / "revision.db"
    _database(path)
    with sqlite3.connect(path) as db:
        db.execute("UPDATE alembic_version SET version_num='7c8e2f19a4b6'")
    repo = Path(__file__).resolve().parents[2]
    assert chain(path, "21b6d8a0e4c9", repo)["direct_successor"] is True
    with pytest.raises(RuntimeError, match="single direct successor"):
        chain(path, "4da15f80c7e2", repo)

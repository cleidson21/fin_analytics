"""SQLite evidence and exact Alembic revision for Invoke-GuardedMigration.ps1.

This helper never selects a database by default and never restores over an origin.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sqlite3
import subprocess
import sys
from pathlib import Path
from contextlib import closing


def _open(path: Path, *, write: bool = False) -> sqlite3.Connection:
    mode = "rw" if write else "ro"
    connection = sqlite3.connect(f"file:{path.as_posix()}?mode={mode}", uri=True, timeout=1)
    if not write:
        connection.execute("PRAGMA query_only=ON")
    connection.execute("PRAGMA foreign_keys=ON")
    return connection


def snapshot(path: Path) -> dict:
    with closing(_open(path)) as connection:
        integrity = [row[0] for row in connection.execute("PRAGMA integrity_check")]
        foreign_keys = [tuple(row) for row in connection.execute("PRAGMA foreign_key_check")]
        tables = [row[0] for row in connection.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
        )]
        hashes = {}
        for table in tables:
            if table == "alembic_version":
                continue
            quoted = '"' + table.replace('"', '""') + '"'
            columns = [row[1] for row in connection.execute(f"PRAGMA table_info({quoted})")]
            projection = ", ".join('"' + name.replace('"', '""') + '"' for name in columns)
            digest = hashlib.sha256()
            count = 0
            for row in connection.execute(f"SELECT {projection} FROM {quoted} ORDER BY {projection}"):
                digest.update(json.dumps(row, default=str, ensure_ascii=False, separators=(",", ":")).encode())
                digest.update(b"\n")
                count += 1
            hashes[table] = {"rows": count, "sha256": digest.hexdigest()}
        version = connection.execute("SELECT version_num FROM alembic_version").fetchone()[0]
    return {"schema": version, "integrity": integrity, "foreign_key_violations": foreign_keys,
            "tables": hashes}


def backup(source: Path, target: Path) -> dict:
    if target.exists():
        raise FileExistsError("Backup destination already exists")
    target.parent.mkdir(parents=True, exist_ok=True)
    with closing(_open(source)) as origin, closing(sqlite3.connect(target)) as destination:
        origin.backup(destination)
        destination.commit()
    with closing(_open(target)) as restored:
        if restored.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
            raise RuntimeError("Backup restore integrity failed")
    return {"backup": str(target), "sha256": hashlib.sha256(target.read_bytes()).hexdigest(),
            "snapshot": snapshot(target)}


def exclusive(path: Path) -> dict:
    with closing(_open(path, write=True)) as connection:
        connection.execute("PRAGMA busy_timeout=1000")
        connection.execute("BEGIN EXCLUSIVE")
        connection.execute("ROLLBACK")
    return {"exclusive_access": "OBSERVED_AT_CHECK_TIME"}


def compare(source: Path, target: Path) -> dict:
    """Compare all original fields, allowing only additive schema changes."""
    with closing(_open(source)) as old, closing(_open(target)) as new:
        old_tables = [row[0] for row in old.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' AND name != 'alembic_version'"
        )]
        for table in old_tables:
            quoted = '"' + table.replace('"', '""') + '"'
            if new.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (table,)).fetchone() is None:
                raise RuntimeError(f"Original table removed: {table}")
            columns = [row[1] for row in old.execute(f"PRAGMA table_info({quoted})")]
            current = {row[1] for row in new.execute(f"PRAGMA table_info({quoted})")}
            if not set(columns).issubset(current):
                raise RuntimeError(f"Original column removed: {table}")
            projection = ", ".join('"' + name.replace('"', '""') + '"' for name in columns)
            def digest(connection):
                value = hashlib.sha256()
                count = 0
                for row in connection.execute(f"SELECT {projection} FROM {quoted} ORDER BY {projection}"):
                    value.update(json.dumps(row, default=str, ensure_ascii=False, separators=(",", ":")).encode())
                    value.update(b"\n")
                    count += 1
                return count, value.hexdigest()
            if digest(old) != digest(new):
                raise RuntimeError(f"Original logical rows changed: {table}")
    return {"preserved_tables": len(old_tables), "original_columns_and_rows_preserved": True}


def chain(path: Path, revision: str, repo: Path) -> dict:
    from alembic.config import Config
    from alembic.script import ScriptDirectory

    scripts = ScriptDirectory.from_config(Config(str(repo / "alembic.ini")))
    current = snapshot(path)["schema"]
    heads = scripts.get_heads()
    if len(heads) != 1:
        raise RuntimeError("Alembic must have exactly one head for a guarded upgrade")
    target = scripts.get_revision(revision)
    if target is None or current == revision:
        raise RuntimeError("Target must be a new linear successor of the installed schema")
    steps = []
    visited = set()
    cursor = target
    while cursor.revision != current:
        if cursor.revision in visited or not isinstance(cursor.down_revision, str):
            raise RuntimeError("Target is not on a single linear path from the installed schema")
        visited.add(cursor.revision)
        steps.append(cursor.revision)
        cursor = scripts.get_revision(cursor.down_revision)
        if cursor is None:
            raise RuntimeError("Target is not on a single linear path from the installed schema")
    steps.reverse()
    return {"installed": current, "authorized_target": revision,
            "direct_successor": len(steps) == 1, "linear_path": steps}


def upgrade(path: Path, revision: str, repo: Path) -> dict:
    env = os.environ.copy()
    env["DATABASE_URL"] = "sqlite+aiosqlite:///" + path.as_posix()
    completed = subprocess.run([sys.executable, "-m", "alembic", "-c", str(repo / "alembic.ini"),
                                "upgrade", revision], cwd=repo, env=env, capture_output=True,
                               text=True, timeout=120)
    if completed.returncode:
        raise RuntimeError(f"Alembic exact revision failed with exit code {completed.returncode}")
    result = snapshot(path)
    if result["schema"] != revision or result["integrity"] != ["ok"] or result["foreign_key_violations"]:
        raise RuntimeError("Post-upgrade schema or integrity mismatch")
    return result


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=("snapshot", "backup", "upgrade", "exclusive", "chain", "compare"))
    parser.add_argument("--db", type=Path, required=True)
    parser.add_argument("--target", type=Path)
    parser.add_argument("--revision")
    args = parser.parse_args()
    path = args.db.resolve(strict=True)
    if args.action == "snapshot":
        value = snapshot(path)
    elif args.action == "exclusive":
        value = exclusive(path)
    elif args.action == "chain":
        if not args.revision:
            parser.error("chain requires --revision")
        value = chain(path, args.revision, Path(__file__).resolve().parents[1])
    elif args.action == "compare":
        if args.target is None:
            parser.error("compare requires --target")
        value = compare(path, args.target.resolve(strict=True))
    elif args.action == "backup":
        if args.target is None:
            parser.error("backup requires --target")
        value = backup(path, args.target.resolve())
    else:
        if not args.revision or not all(c in "0123456789abcdef" for c in args.revision):
            parser.error("upgrade requires an exact hexadecimal revision")
        value = upgrade(path, args.revision, Path(__file__).resolve().parents[1])
    print(json.dumps(value, ensure_ascii=False, sort_keys=True))


if __name__ == "__main__":
    main()

"""Read-only inventory of the exact private backup layout produced by OPS."""
from __future__ import annotations

import hashlib
import re
import sqlite3
from datetime import datetime, timezone
from pathlib import Path


_OPS_ID = re.compile(r"^\d{8}T\d{6}Z-[0-9a-f]{32}$")


def list_ops_backups(root: Path, *, limit: int = 10) -> dict:
    """Inspect only OPS session directories, never arbitrary filesystem paths."""
    if not 1 <= limit <= 20:
        raise ValueError("BACKUP_INVENTORY_LIMIT_INVALID")
    if not root.is_absolute() or not root.is_dir() or root.is_symlink() or root.is_junction():
        return {"state": "NO_RECOGNIZED_BACKUPS", "items": [], "paths_disclosed": False}
    try:
        sessions = sorted((item for item in root.iterdir()
                           if item.is_dir() and not item.is_symlink() and not item.is_junction()
                           and _OPS_ID.fullmatch(item.name)),
                          key=lambda item: item.name, reverse=True)[:limit]
    except OSError:
        return {"state": "UNAVAILABLE", "items": [], "paths_disclosed": False}
    items = []
    for session in sessions:
        backup = session / "before.db"
        item = {"id": session.name, "created_at_from_ops_name":
                datetime.strptime(session.name[:16], "%Y%m%dT%H%M%SZ").replace(
                    tzinfo=timezone.utc).isoformat(),
                "size_bytes": None, "sha256": None,
                "hash_status": "NOT_COMPARED_WITH_RECORDED_DIGEST",
                "schema_version": None,
                "quick_check": None, "state": "UNAVAILABLE"}
        if not backup.is_file() or backup.is_symlink() or backup.is_junction():
            items.append(item)
            continue
        try:
            before = backup.stat()
            digest = hashlib.sha256()
            with backup.open("rb") as stream:
                for block in iter(lambda: stream.read(1024 * 1024), b""):
                    digest.update(block)
            with sqlite3.connect(backup.as_uri() + "?mode=ro", uri=True) as db:
                check = db.execute("PRAGMA quick_check(1)").fetchone()
                try:
                    version = db.execute("SELECT version_num FROM alembic_version").fetchone()
                except sqlite3.DatabaseError:
                    version = None
            after = backup.stat()
            if (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
                item["state"] = "CHANGED_DURING_READ"
                items.append(item)
                continue
            item.update(size_bytes=after.st_size, sha256=digest.hexdigest(),
                        schema_version=version[0] if version else None,
                        quick_check=check[0] if check else None,
                        state=("CHECK_FAILED" if not check or check[0] != "ok" else
                               "SCHEMA_UNAVAILABLE" if not version else "VERIFIED_QUICK_CHECK"))
        except (OSError, sqlite3.DatabaseError, ValueError):
            item["state"] = "UNAVAILABLE"
        items.append(item)
    state = ("NO_RECOGNIZED_BACKUPS" if not items else
             "AVAILABLE" if all(item["state"] == "VERIFIED_QUICK_CHECK" for item in items)
             else "PARTIAL")
    return {"state": state,
            "items": items, "paths_disclosed": False,
            "verification": "SHA256_AND_READ_ONLY_QUICK_CHECK_NOT_RESTORE_TEST",
            "evaluated_at": datetime.now(timezone.utc).isoformat()}

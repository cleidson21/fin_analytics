"""Three bounded SQLite query-plan trials, entirely in disposable synthetic DBs.

Run: python project/wealth-intelligence/research/lab_rnd02_sqlite.py
Plans and timings do not authorize an operational index or migration.
"""

from __future__ import annotations

import json
import sqlite3
import statistics
import tempfile
import time
from pathlib import Path


def _median_ms(action, repetitions: int = 30) -> float:
    samples = []
    for _ in range(repetitions):
        start = time.perf_counter_ns()
        action()
        samples.append((time.perf_counter_ns() - start) / 1_000_000)
    return round(statistics.median(samples), 4)


def trial(name: str, ddl: str, rows: list[tuple], insert: str, query: str,
          params: tuple, index: str, extra_indexes: tuple[str, ...] = ()) -> dict:
    with tempfile.TemporaryDirectory(prefix="rnd02_sqlite_") as folder:
        db = sqlite3.connect(Path(folder) / "synthetic.db")
        db.execute("PRAGMA journal_mode=WAL")
        db.execute(ddl)
        for existing_index in extra_indexes:
            db.execute(existing_index)
        db.executemany(insert, rows)
        db.commit()
        def plan():
            return [part[3] for part in db.execute("EXPLAIN QUERY PLAN " + query, params)]
        def read():
            return db.execute(query, params).fetchall()
        def write_100() -> float:
            db.execute("SAVEPOINT benchwrite")
            start = time.perf_counter_ns()
            db.executemany(insert, rows[:100])
            elapsed = (time.perf_counter_ns() - start) / 1_000_000
            db.execute("ROLLBACK TO benchwrite")
            db.execute("RELEASE benchwrite")
            return round(elapsed, 4)
        before_plan, before_rows = plan(), read()
        before_ms = _median_ms(read)
        write_without_index_ms = write_100()
        db.execute(index)
        db.commit()
        after_plan, after_rows = plan(), read()
        after_ms = _median_ms(read)
        # Same-date ties have no secondary sort in the inspected read model.
        # Compare the logical multiset, not SQLite's incidental tie order.
        equivalent = sorted(before_rows) == sorted(after_rows)
        # Batch write cost is measured separately; no extrapolation to live WAL.
        write_with_index_ms = write_100()
        db.close()
        assert equivalent
        return {"candidate": name, "rows": len(rows), "results": len(after_rows),
                "before_plan": before_plan, "after_plan": after_plan,
                "before_median_ms": before_ms, "after_median_ms": after_ms,
                "write_100_without_index_ms": write_without_index_ms,
                "write_100_with_index_ms": write_with_index_ms}


def run() -> dict:
    transactions = [(i, "CLASSIFIED" if i % 4 else "PENDING", "SAIDA" if i % 3 else "ENTRADA",
                     f"2026-{i % 12 + 1:02d}-{i % 28 + 1:02d}") for i in range(30_000)]
    logs = [(i, f"owner-{i % 5}", f"2026-12-{i % 28 + 1:02d}T10:00:00") for i in range(12_000)]
    positions = [(i, f"account-{i % 3}", f"asset-{i % 500}",
                  f"2026-{i % 12 + 1:02d}-{i % 28 + 1:02d}") for i in range(20_000)]
    results = [
        trial("recurring_month_window",
              "CREATE TABLE transactions(id INTEGER, governance_status TEXT, economic_classification TEXT, date TEXT)",
              transactions, "INSERT INTO transactions VALUES (?,?,?,?)",
              "SELECT id FROM transactions WHERE governance_status=? AND economic_classification=? AND date>=? AND date<?",
              ("CLASSIFIED", "SAIDA", "2026-09-01", "2026-12-01"),
              "CREATE INDEX trial_transactions_class_date ON transactions(governance_status,economic_classification,date)"),
        trial("owner_import_history",
              "CREATE TABLE sync_logs(id INTEGER, user_id TEXT, start_time TEXT)",
              logs, "INSERT INTO sync_logs VALUES (?,?,?)",
              "SELECT id FROM sync_logs WHERE user_id=? ORDER BY start_time DESC LIMIT 50",
              ("owner-1",),
              "CREATE INDEX trial_sync_logs_owner_time ON sync_logs(user_id,start_time DESC)"),
        trial("owned_position_as_of",
              "CREATE TABLE position_snapshots(id INTEGER, account_id TEXT, asset_id TEXT, reference_date TEXT)",
              positions, "INSERT INTO position_snapshots VALUES (?,?,?,?)",
              "SELECT asset_id,reference_date FROM position_snapshots WHERE account_id=? AND reference_date<=? ORDER BY reference_date DESC",
              ("account-1", "2026-10-31"),
              "CREATE INDEX trial_position_account_date ON position_snapshots(account_id,reference_date DESC)",
              ("CREATE INDEX existing_position_account ON position_snapshots(account_id)",
               "CREATE INDEX existing_position_date ON position_snapshots(reference_date)",
               "CREATE INDEX existing_position_account_asset_date ON position_snapshots(account_id,asset_id,reference_date)")),
    ]
    return {"runtime": sqlite3.sqlite_version, "environment": "DISPOSABLE_SYNTHETIC_ONLY",
            "candidates": results, "concurrent_write_test": "NOT_RUN"}


if __name__ == "__main__":
    print(json.dumps(run(), sort_keys=True))

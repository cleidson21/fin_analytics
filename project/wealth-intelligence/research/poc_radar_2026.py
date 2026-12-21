"""Offline, synthetic technology-radar experiments. Never opens the app database."""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import sqlite3
import statistics
import time
import xml.etree.ElementTree as ET
from decimal import Decimal, InvalidOperation


def ofx_identity() -> dict[str, object]:
    """Proof of account-scoped FITID; XML OFX only, not a production parser."""
    template = """<?xml version="1.0"?><OFX><FI><FID>{fi}</FID></FI>
    <BANKACCTFROM><ACCTID>{account}</ACCTID></BANKACCTFROM><BANKTRANLIST>
    <STMTTRN><FITID>{fitid}</FITID><DTPOSTED>20261215</DTPOSTED>
    <TRNAMT>-10.25</TRNAMT><NAME>Synthetic purchase</NAME></STMTTRN>
    </BANKTRANLIST></OFX>"""
    payloads = [
        template.format(fi="BANK_A", account="CARD_1", fitid="T1").encode(),
        template.format(fi="BANK_A", account="CARD_1", fitid="T1").encode(),
        template.format(fi="BANK_A", account="CARD_2", fitid="T1").encode(),
        template.format(fi="BANK_B", account="CARD_1", fitid="T1").encode(),
    ]
    seen: dict[tuple[str, str, str], str] = {}
    duplicates = 0
    amounts: list[str] = []
    for raw in payloads:
        if len(raw) > 1_000_000 or b"<!DOCTYPE" in raw.upper() or b"<!ENTITY" in raw.upper():
            raise ValueError("unsafe OFX document")
        root = ET.parse(io.BytesIO(raw)).getroot()
        key = (root.findtext("FI/FID"), root.findtext("BANKACCTFROM/ACCTID"),
               root.findtext("BANKTRANLIST/STMTTRN/FITID"))
        if not all(key):
            raise ValueError("missing source identity")
        money = root.findtext("BANKTRANLIST/STMTTRN/TRNAMT")
        try:
            amount = Decimal(money)
        except (InvalidOperation, TypeError) as error:
            raise ValueError("invalid monetary amount") from error
        if not amount.is_finite():
            raise ValueError("non-finite monetary amount")
        digest = hashlib.sha256(raw).hexdigest()
        if key in seen:
            if seen[key] != digest:
                raise ValueError("same identity, changed evidence requires review")
            duplicates += 1
            continue
        seen[key] = digest
        amounts.append(str(amount))
    assert len(seen) == 3 and duplicates == 1 and amounts == ["-10.25"] * 3
    return {"experiment": "ofx_identity", "documents": len(payloads),
            "unique_account_scoped_facts": len(seen), "exact_duplicates": duplicates,
            "amounts": amounts, "purchase_group_identity": "UNAVAILABLE"}


def market_cache() -> dict[str, object]:
    """Persistent synthetic cache; 429 opens a circuit, stale stays labeled."""
    db = sqlite3.connect(":memory:")
    db.execute("""CREATE TABLE cache (
        source TEXT NOT NULL, instrument TEXT NOT NULL, field TEXT NOT NULL,
        contract TEXT NOT NULL, fetched_at INTEGER NOT NULL, expires_at INTEGER NOT NULL,
        payload TEXT NOT NULL, provenance TEXT NOT NULL,
        PRIMARY KEY (source, instrument, field, contract))""")
    calls = 0
    now = 1_000
    circuit_until = 0

    def read(*, force: bool = False) -> dict[str, object]:
        nonlocal calls, now, circuit_until
        key = ("DEMO", "SYNTH3", "close", "v1")
        row = db.execute("""SELECT fetched_at, expires_at, payload, provenance
            FROM cache WHERE source=? AND instrument=? AND field=? AND contract=?""", key).fetchone()
        if row and now < row[1] and not force:
            return {"state": "FRESH", "value": row[2], "source": row[3]}
        if now < circuit_until:
            return {"state": "STALE" if row else "UNAVAILABLE",
                    "value": row[2] if row else None, "source": row[3] if row else None}
        calls += 1
        if calls == 2:  # synthetic provider quota response
            circuit_until = now + 60
            return {"state": "STALE" if row else "UNAVAILABLE",
                    "value": row[2] if row else None, "source": row[3] if row else None}
        payload = "12.3456"  # unit price is not money rounded to cents
        db.execute("""INSERT OR REPLACE INTO cache VALUES (?,?,?,?,?,?,?,?)""",
                   (*key, now, now + 30, payload, "DEMO_SYNTHETIC"))
        db.commit()
        return {"state": "FRESH", "value": payload, "source": "DEMO_SYNTHETIC"}

    states = [read()["state"] for _ in range(10)]
    now += 31
    states.append(read()["state"])  # 429, no blind retry
    states.extend(read()["state"] for _ in range(10))  # circuit open
    now += 61
    states.append(read()["state"])  # recovery
    assert calls == 3 and states.count("FRESH") == 11 and states.count("STALE") == 11
    return {"experiment": "market_cache", "logical_reads": len(states),
            "provider_calls": calls, "states": {x: states.count(x) for x in set(states)},
            "unit_price": "12.3456", "remote_calls": 0}


def sqlite_index() -> dict[str, object]:
    """Compare one month/account query with and without an index in memory."""
    db = sqlite3.connect(":memory:")
    db.execute("CREATE TABLE observations (account TEXT, day TEXT, value TEXT)")
    db.executemany("INSERT INTO observations VALUES (?,?,?)", (
        (f"A{i % 20:02d}", f"2026-{1 + i % 12:02d}-{1 + i % 28:02d}", str(i))
        for i in range(40_000)
    ))
    sql = ("SELECT count(*) FROM observations WHERE account=? "
           "AND day>=? AND day<?")
    args = ("A01", "2026-06-01", "2026-07-01")

    def measure() -> tuple[str, float, int]:
        plan = " | ".join(row[3] for row in db.execute("EXPLAIN QUERY PLAN " + sql, args))
        durations = []
        count = 0
        for _ in range(50):
            start = time.perf_counter_ns()
            count = db.execute(sql, args).fetchone()[0]
            durations.append((time.perf_counter_ns() - start) / 1_000_000)
        return plan, round(statistics.median(durations), 4), count

    before = measure()
    db.execute("CREATE INDEX idx_observations_account_day ON observations(account, day)")
    after = measure()
    assert before[2] == after[2] and before[2] > 0
    assert "SCAN" in before[0] and "SEARCH" in after[0]
    return {"experiment": "sqlite_index", "rows": 40_000,
            "before": {"plan": before[0], "median_ms": before[1], "count": before[2]},
            "after": {"plan": after[0], "median_ms": after[1], "count": after[2]},
            "sqlite_version": sqlite3.sqlite_version}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("experiment", choices=["all", "ofx", "cache", "index"])
    selected = parser.parse_args().experiment
    experiments = {"ofx": ofx_identity, "cache": market_cache, "index": sqlite_index}
    outputs = [function() for name, function in experiments.items()
               if selected in ("all", name)]
    print(json.dumps(outputs, ensure_ascii=False, indent=2))

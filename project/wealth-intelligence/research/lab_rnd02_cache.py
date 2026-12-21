"""Disposable persistent market-cache experiment; no production provider or data.

Run: python project/wealth-intelligence/research/lab_rnd02_cache.py
No network, credentials, portfolio identifiers, or operational database access.
"""

from __future__ import annotations

import json
import sqlite3
import statistics
import tempfile
import threading
import time
import unittest
from dataclasses import dataclass
from pathlib import Path
from typing import Callable


@dataclass(frozen=True)
class Key:
    source: str
    instrument: str
    field: str
    period: str
    adjustment: str

    def canonical(self) -> str:
        if not all(vars(self).values()) or self.adjustment not in ("NOMINAL", "ADJUSTED", "TOTAL_RETURN", "NA"):
            raise ValueError("INVALID_CACHE_IDENTITY")
        return json.dumps(vars(self), sort_keys=True, separators=(",", ":"))


class ProviderError(Exception):
    def __init__(self, status: str):
        self.status = status


class FakeProvider:
    def __init__(self, *, delay: float = 0.005):
        self.calls = 0
        self.delay = delay
        self.next_error: str | None = None

    def fetch(self, key: Key) -> dict:
        self.calls += 1
        time.sleep(self.delay)
        if self.next_error:
            status, self.next_error = self.next_error, None
            raise ProviderError(status)
        return {"value": "12.3456", "reference": "2026-12-18", "source": key.source,
                "adjustment": key.adjustment, "synthetic": True}


class CacheLab:
    """Process-local single-flight; persistent cache/quota/circuit for lab semantics."""

    def __init__(self, path: Path, provider: FakeProvider, *, now: Callable[[], int],
                 ttl_seconds: int = 60, quota: int = 4):
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("""CREATE TABLE IF NOT EXISTS observations (
            key TEXT PRIMARY KEY, source TEXT NOT NULL, fetched INTEGER NOT NULL,
            expires INTEGER NOT NULL, payload TEXT NOT NULL)""")
        self.db.execute("""CREATE TABLE IF NOT EXISTS budgets (
            source TEXT PRIMARY KEY, window INTEGER NOT NULL, calls INTEGER NOT NULL,
            circuit_until INTEGER NOT NULL)""")
        self.db.commit()
        self.provider = provider
        self.now = now
        self.ttl_seconds = ttl_seconds
        self.quota = quota
        self.lock = threading.RLock()
        self.key_locks: dict[str, threading.Lock] = {}
        self.hits = 0
        self.misses = 0

    def close(self) -> None:
        self.db.close()

    def read(self, key: Key, *, allow_stale: bool = False) -> dict:
        identity = key.canonical()
        with self.lock:
            key_lock = self.key_locks.setdefault(identity, threading.Lock())
        with key_lock:  # same-key requests deduplicate even while provider is slow
            with self.lock:
                now = int(self.now())
                row = self.db.execute("SELECT fetched,expires,payload FROM observations WHERE key=?", (identity,)).fetchone()
                if row and row[1] > now:
                    self.hits += 1
                    return {"state": "FRESH", "fetched_at": row[0], **json.loads(row[2])}
                self.misses += 1
                budget = self.db.execute("SELECT window,calls,circuit_until FROM budgets WHERE source=?",
                                         (key.source,)).fetchone()
                window = now // 60
                calls = budget[1] if budget and budget[0] == window else 0
                circuit_until = budget[2] if budget else 0
                if circuit_until > now:
                    return self._unavailable("CIRCUIT_OPEN", row, allow_stale)
                if calls >= self.quota:
                    return self._unavailable("LOCAL_QUOTA", row, allow_stale)
                # A real adapter needs cross-process acquisition locking before
                # billing a shared quota; this trial only proves local single-flight.
                self.db.execute("INSERT OR REPLACE INTO budgets VALUES (?,?,?,?)",
                                (key.source, window, calls + 1, circuit_until))
                self.db.commit()
            try:
                payload = self.provider.fetch(key)
            except ProviderError as error:
                if error.status == "TIMEOUT":
                    # One bounded retry only. A real adapter must obey its
                    # provider's Retry-After and total request deadline.
                    time.sleep(0.001)
                    with self.lock:
                        if calls + 1 >= self.quota:
                            return self._unavailable("LOCAL_QUOTA", row, allow_stale)
                        self.db.execute("UPDATE budgets SET calls=calls+1 WHERE source=?", (key.source,))
                        self.db.commit()
                    try:
                        payload = self.provider.fetch(key)
                    except ProviderError as retry_error:
                        return self._unavailable(retry_error.status, row, allow_stale)
                else:
                    with self.lock:
                        if error.status in ("429", "403"):
                            until = now + (60 if error.status == "429" else 300)
                            self.db.execute("UPDATE budgets SET circuit_until=? WHERE source=?", (until, key.source))
                            self.db.commit()
                    return self._unavailable(error.status, row, allow_stale)
            with self.lock:
                self.db.execute("INSERT OR REPLACE INTO observations VALUES (?,?,?,?,?)",
                                (identity, key.source, now, now + self.ttl_seconds,
                                 json.dumps(payload, sort_keys=True)))
                self.db.commit()
            return {"state": "FRESH", "fetched_at": now, **payload}

    @staticmethod
    def _unavailable(reason: str, row: tuple | None, allow_stale: bool) -> dict:
        if allow_stale and row:
            return {"state": "STALE", "reason": reason, "fetched_at": row[0], **json.loads(row[2])}
        return {"state": "UNAVAILABLE", "reason": reason, "value": None}


class LabTests(unittest.TestCase):
    def test_restart_freshness_adjustment_and_quota(self) -> None:
        with tempfile.TemporaryDirectory(prefix="rnd02_cache_") as folder:
            path = Path(folder) / "cache.db"
            timebox = [1_000]
            provider = FakeProvider()
            key = Key("FAKE", "SYNTH3", "close", "1mo", "NOMINAL")
            adjusted = Key("FAKE", "SYNTH3", "close", "1mo", "ADJUSTED")
            first = CacheLab(path, provider, now=lambda: timebox[0], quota=3)
            self.assertEqual(first.read(key)["value"], "12.3456")
            self.assertEqual(first.read(key)["state"], "FRESH")
            first.close()
            second = CacheLab(path, provider, now=lambda: timebox[0], quota=3)
            self.assertEqual(second.read(key)["state"], "FRESH")
            self.assertEqual(provider.calls, 1)
            self.assertEqual(second.read(adjusted)["adjustment"], "ADJUSTED")
            timebox[0] += 61
            provider.next_error = "429"
            self.assertEqual(second.read(key, allow_stale=True)["state"], "STALE")
            self.assertEqual(second.read(key)["reason"], "CIRCUIT_OPEN")
            second.close()

    def test_concurrent_singleflight_and_403_no_fallback(self) -> None:
        with tempfile.TemporaryDirectory(prefix="rnd02_cache_") as folder:
            provider = FakeProvider(delay=0.025)
            cache = CacheLab(Path(folder) / "cache.db", provider, now=lambda: 1_000)
            key = Key("FAKE", "SYNTH3", "close", "1mo", "NOMINAL")
            values: list[dict] = []
            threads = [threading.Thread(target=lambda: values.append(cache.read(key))) for _ in range(12)]
            for thread in threads:
                thread.start()
            for thread in threads:
                thread.join()
            self.assertEqual(provider.calls, 1)
            self.assertEqual(len(values), 12)
            self.assertEqual(cache.hits, 11)
            other = Key("FAKE", "SYNTH4", "close", "1mo", "NOMINAL")
            provider.next_error = "403"
            self.assertEqual(cache.read(other)["reason"], "403")
            self.assertEqual(cache.read(other)["state"], "UNAVAILABLE")
            cache.close()

    def test_provider_unavailable_without_fallback(self) -> None:
        with tempfile.TemporaryDirectory(prefix="rnd02_cache_") as folder:
            provider = FakeProvider(delay=0)
            provider.next_error = "UNAVAILABLE"
            cache = CacheLab(Path(folder) / "cache.db", provider, now=lambda: 1_000)
            key = Key("FAKE", "SYNTH3", "close", "1mo", "NOMINAL")
            self.assertEqual(cache.read(key), {"state": "UNAVAILABLE", "reason": "UNAVAILABLE", "value": None})
            self.assertEqual(provider.calls, 1)
            cache.close()

    def test_timeout_retry_budget_and_persistent_quota(self) -> None:
        with tempfile.TemporaryDirectory(prefix="rnd02_cache_") as folder:
            path = Path(folder) / "cache.db"
            provider = FakeProvider(delay=0)
            provider.next_error = "TIMEOUT"
            first = CacheLab(path, provider, now=lambda: 1_000, quota=2)
            key = Key("FAKE", "SYNTH3", "close", "1mo", "NOMINAL")
            self.assertEqual(first.read(key)["state"], "FRESH")
            self.assertEqual(provider.calls, 2)
            first.close()
            second = CacheLab(path, provider, now=lambda: 1_000, quota=2)
            other = Key("FAKE", "SYNTH4", "close", "1mo", "NOMINAL")
            self.assertEqual(second.read(other)["reason"], "LOCAL_QUOTA")
            self.assertEqual(provider.calls, 2)
            second.close()


def benchmark() -> dict:
    with tempfile.TemporaryDirectory(prefix="rnd02_cache_bench_") as folder:
        key = Key("FAKE", "SYNTH3", "close", "1mo", "NOMINAL")
        baseline = FakeProvider(delay=0.002)
        raw_latencies = []
        for _ in range(20):
            started = time.perf_counter_ns()
            baseline.fetch(key)
            raw_latencies.append((time.perf_counter_ns() - started) / 1_000_000)
        cached = FakeProvider(delay=0.002)
        cache = CacheLab(Path(folder) / "cache.db", cached, now=lambda: 1_000)
        cache_latencies = []
        for _ in range(20):
            started = time.perf_counter_ns()
            cache.read(key)
            cache_latencies.append((time.perf_counter_ns() - started) / 1_000_000)
        result = {"logical_reads": 20, "baseline_provider_calls": baseline.calls,
                  "cached_provider_calls": cached.calls, "cache_hit_rate": cache.hits / 20,
                  "baseline_median_ms": round(statistics.median(raw_latencies), 4),
                  "cached_median_ms": round(statistics.median(cache_latencies), 4),
                  "source": "FAKE_ONLY", "license_validation": "PENDING_PER_REAL_SOURCE"}
        cache.close()
        return result


if __name__ == "__main__":
    result = unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(LabTests))
    print(json.dumps({"tests": result.testsRun, "failures": len(result.failures),
                      "errors": len(result.errors), "benchmark": benchmark()}, sort_keys=True))
    raise SystemExit(0 if result.wasSuccessful() else 1)

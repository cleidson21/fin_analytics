"""Data Hub 02 / 02.1.1 — Governed persistent public-market cache, source rights, and resilience layer.

Architectural invariants (P0, P1, P2 & P4):
- Plugs behind MarketDataService without rebuilding financial Engines or creating an Alembic
  migration on the financial database (`e4b6a2c9d713` stays untouched).
- Strict semantic separation across nominal quote, adjusted quote, corporate event, announced
  dividend, received payment, macro indicator, certified wealth, and market observation.
- NEVER falls back across semantically different categories or promotes public observations to
  certified financial truth (`RECEIVED_PAYMENT` and `CERTIFIED_WEALTH` are unconditionally blocked).
- Enforces per-source AND per-dataset retention rights (Data Hub 02.1 documentary findings):
  - `BCB_SGS`: persistent cache authorized ONLY for individually verified ODbL datasets
    (initially `SGS_432` Meta Selic JSON). Unverified BCB series stay memory-only.
  - `CVM_OPEN_DATA`: persistent cache authorized ONLY for individually verified ODbL open
    datasets (`DFP`, `FCA`, `IPE`).
  - `BRAPI`: `persist_allowed=False` (`PENDING_TERMS_VERIFICATION`) — memory-only bounded cache.
  - `YFINANCE`: `persist_allowed=False` (`PROHIBITED_BY_POLICY`) — never financial authority or fallback.
- Distinguishes three explicit temporal bounds:
  1. `expires_at` (freshness TTL),
  2. `max_stale_until` (bounded stale tolerance during upstream failure/429),
  3. `retain_until` (physical retention deadline — expired rows are transactionally purged from disk).
- Cross-instance and cross-process single-flight deduplication via atomic SQLite acquisition leases
  (`market_acquisition_leases`) with abandonment recovery, late-completion fencing (`lease_token`),
  and ZERO open SQLite transactions during external provider I/O.
- Fail-closed integrity verification (`integrity_sha256`, JSON/Decimal/key validation): corrupt rows
  are isolated/removed and yield `UNAVAILABLE` without delivering adulterated data or invoking provider.
- Conditional HTTP 304 (`NOT_MODIFIED`) accepted ONLY when a verifiable validator (`ETag` or
  `Last-Modified`) was stored on the validated entry and sent on the request; never extends beyond
  `retain_until`.
- Bounded storage capacity (`max_store_bytes`, default 256 MiB across `.sqlite`/`-wal`/`-shm`,
  warning at 80%, `max_entries=512`, `max_payload_bytes=1 MiB`) + runtime source revocation.
"""
from __future__ import annotations

import base64
import hashlib
import json
import os
import random
import sqlite3
import threading
import time
import zlib
from dataclasses import dataclass, field
from datetime import timezone
from decimal import Decimal, InvalidOperation
from email.utils import parsedate_to_datetime
from enum import Enum
from pathlib import Path
from typing import Any, Callable, Mapping
from uuid import uuid4


class MarketSemanticCategory(str, Enum):
    NOMINAL_QUOTE = "NOMINAL_QUOTE"
    ADJUSTED_QUOTE = "ADJUSTED_QUOTE"
    CORPORATE_EVENT = "CORPORATE_EVENT"
    ANNOUNCED_DIVIDEND = "ANNOUNCED_DIVIDEND"
    RECEIVED_PAYMENT = "RECEIVED_PAYMENT"
    MACRO_INDICATOR = "MACRO_INDICATOR"
    CERTIFIED_WEALTH = "CERTIFIED_WEALTH"
    MARKET_OBSERVATION = "MARKET_OBSERVATION"


class AdjustmentMode(str, Enum):
    NOMINAL = "NOMINAL"
    ADJUSTED = "ADJUSTED"
    TOTAL_RETURN = "TOTAL_RETURN"
    NA = "NA"


class CacheReadState(str, Enum):
    FRESH = "FRESH"
    STALE = "STALE"
    UNAVAILABLE = "UNAVAILABLE"
    BLOCKED = "BLOCKED"


class RetentionRightsState(str, Enum):
    AUTHORIZED_PUBLIC_OFFICIAL = "AUTHORIZED_PUBLIC_OFFICIAL"
    PENDING_TERMS_VERIFICATION = "PENDING_TERMS_VERIFICATION"
    PROHIBITED_BY_POLICY = "PROHIBITED_BY_POLICY"
    REVOKED = "REVOKED"
    NOT_ADMITTED = "NOT_ADMITTED"


class ProviderFetchErrorKind(str, Enum):
    TIMEOUT = "TIMEOUT"
    RATE_LIMITED = "RATE_LIMITED"  # HTTP 429
    UNAUTHORIZED = "UNAUTHORIZED"  # HTTP 401
    FORBIDDEN = "FORBIDDEN"  # HTTP 403
    SERVER_ERROR = "SERVER_ERROR"  # HTTP 5xx
    UNAVAILABLE = "UNAVAILABLE"
    NOT_MODIFIED = "NOT_MODIFIED"  # HTTP 304 conditional refresh


class ProviderFetchError(Exception):
    """Structured upstream error carrying HTTP/rate-limit metadata without leaking secrets."""

    def __init__(
        self,
        kind: ProviderFetchErrorKind,
        *,
        http_status: int | None = None,
        retry_after: str | int | None = None,
        provider_remaining: int | None = None,
        provider_limit: int | None = None,
        provider_reset_at: str | None = None,
        response_etag: str | None = None,
        response_last_modified: str | None = None,
        conditional_request_sent: bool = False,
    ) -> None:
        self.kind = kind
        self.http_status = http_status
        self.retry_after = retry_after
        self.provider_remaining = provider_remaining
        self.provider_limit = provider_limit
        self.provider_reset_at = provider_reset_at
        self.response_etag = response_etag
        self.response_last_modified = response_last_modified
        self.conditional_request_sent = conditional_request_sent
        super().__init__(kind.value)


@dataclass(frozen=True)
class CategoryFreshnessPolicy:
    category: MarketSemanticCategory
    ttl_seconds: int
    max_stale_seconds: int
    admitted_adjustments: frozenset[AdjustmentMode]
    public_cache_allowed: bool = True


CATEGORY_FRESHNESS_POLICIES: Mapping[MarketSemanticCategory, CategoryFreshnessPolicy] = {
    MarketSemanticCategory.NOMINAL_QUOTE: CategoryFreshnessPolicy(
        category=MarketSemanticCategory.NOMINAL_QUOTE,
        ttl_seconds=15 * 60,
        max_stale_seconds=60 * 60,
        admitted_adjustments=frozenset({AdjustmentMode.NOMINAL}),
    ),
    MarketSemanticCategory.ADJUSTED_QUOTE: CategoryFreshnessPolicy(
        category=MarketSemanticCategory.ADJUSTED_QUOTE,
        ttl_seconds=60 * 60,
        max_stale_seconds=24 * 60 * 60,
        admitted_adjustments=frozenset({AdjustmentMode.ADJUSTED, AdjustmentMode.TOTAL_RETURN}),
    ),
    MarketSemanticCategory.CORPORATE_EVENT: CategoryFreshnessPolicy(
        category=MarketSemanticCategory.CORPORATE_EVENT,
        ttl_seconds=6 * 60 * 60,
        max_stale_seconds=48 * 60 * 60,
        admitted_adjustments=frozenset({AdjustmentMode.NA}),
    ),
    MarketSemanticCategory.ANNOUNCED_DIVIDEND: CategoryFreshnessPolicy(
        category=MarketSemanticCategory.ANNOUNCED_DIVIDEND,
        ttl_seconds=6 * 60 * 60,
        max_stale_seconds=48 * 60 * 60,
        admitted_adjustments=frozenset({AdjustmentMode.NA}),
    ),
    MarketSemanticCategory.MACRO_INDICATOR: CategoryFreshnessPolicy(
        category=MarketSemanticCategory.MACRO_INDICATOR,
        ttl_seconds=6 * 60 * 60,
        max_stale_seconds=72 * 60 * 60,
        admitted_adjustments=frozenset({AdjustmentMode.NA}),
    ),
    MarketSemanticCategory.MARKET_OBSERVATION: CategoryFreshnessPolicy(
        category=MarketSemanticCategory.MARKET_OBSERVATION,
        ttl_seconds=30 * 60,
        max_stale_seconds=6 * 60 * 60,
        admitted_adjustments=frozenset({AdjustmentMode.NOMINAL, AdjustmentMode.ADJUSTED, AdjustmentMode.NA}),
    ),
    # Public observations can NEVER populate received payments or certified wealth
    MarketSemanticCategory.RECEIVED_PAYMENT: CategoryFreshnessPolicy(
        category=MarketSemanticCategory.RECEIVED_PAYMENT,
        ttl_seconds=0,
        max_stale_seconds=0,
        admitted_adjustments=frozenset({AdjustmentMode.NA}),
        public_cache_allowed=False,
    ),
    MarketSemanticCategory.CERTIFIED_WEALTH: CategoryFreshnessPolicy(
        category=MarketSemanticCategory.CERTIFIED_WEALTH,
        ttl_seconds=0,
        max_stale_seconds=0,
        admitted_adjustments=frozenset({AdjustmentMode.NA}),
        public_cache_allowed=False,
    ),
}


@dataclass(frozen=True)
class SourceRetentionPolicy:
    source_id: str
    rights_state: RetentionRightsState
    persist_allowed: bool
    max_retention_seconds: int
    local_quota_limit: int
    local_quota_window_seconds: int
    attribution_required: bool
    notes: str
    # Individually verified datasets/instruments eligible for disk persistence.
    # None means no dataset-level restriction (only if persist_allowed=True); empty frozenset blocks all.
    verified_datasets: frozenset[str] = field(default_factory=frozenset)


# Individually verified ODbL public datasets (Data Hub 02.1 documentary audit, 22/12/2026)
VERIFIED_BCB_PERSISTENT_DATASETS = frozenset({"SGS_432", "BCB_SGS_432", "SELIC"})
VERIFIED_CVM_PERSISTENT_DATASETS = frozenset({
    "CVM_DFP",
    "CVM_FCA",
    "CVM_IPE",
    "PETROBRAS_DFP_2024",
    "PETROBRAS_DFP_2025",
    "CVM_FCA_2024",
    "CVM_FCA_2025",
    "CVM_FCA_2026",
    "CVM_IPE_2026",
})

DEFAULT_SOURCE_RETENTION_POLICIES: Mapping[str, SourceRetentionPolicy] = {
    "BCB_SGS": SourceRetentionPolicy(
        source_id="BCB_SGS",
        rights_state=RetentionRightsState.AUTHORIZED_PUBLIC_OFFICIAL,
        persist_allowed=True,
        max_retention_seconds=30 * 24 * 60 * 60,
        local_quota_limit=60,
        local_quota_window_seconds=3600,
        attribution_required=True,
        notes=(
            "Persistência em SQLite autorizada apenas para séries com licença ODbL verificada "
            "individualmente (SGS 432 Meta Selic JSON; atribuição obrigatória). Demais séries "
            "permanecem em memória até verificação documental."
        ),
        verified_datasets=VERIFIED_BCB_PERSISTENT_DATASETS,
    ),
    "CVM_OPEN_DATA": SourceRetentionPolicy(
        source_id="CVM_OPEN_DATA",
        rights_state=RetentionRightsState.AUTHORIZED_PUBLIC_OFFICIAL,
        persist_allowed=True,
        max_retention_seconds=30 * 24 * 60 * 60,
        local_quota_limit=30,
        local_quota_window_seconds=3600,
        attribution_required=True,
        notes=(
            "Persistência em SQLite autorizada apenas para conjuntos abertos ODbL verificados "
            "(FCA, DFP e IPE; atribuição obrigatória por dataset)."
        ),
        verified_datasets=VERIFIED_CVM_PERSISTENT_DATASETS,
    ),
    "BRAPI": SourceRetentionPolicy(
        source_id="BRAPI",
        rights_state=RetentionRightsState.PENDING_TERMS_VERIFICATION,
        persist_allowed=False,
        max_retention_seconds=0,
        local_quota_limit=12,
        local_quota_window_seconds=86400,
        attribution_required=True,
        notes=(
            "Retenção persistente bloqueada (HOLD) até confirmação escrita dos termos do plano "
            "vigente da brapi.dev; apenas cache em memória limitado por processo."
        ),
        verified_datasets=frozenset(),
    ),
    "YFINANCE": SourceRetentionPolicy(
        source_id="YFINANCE",
        rights_state=RetentionRightsState.PROHIBITED_BY_POLICY,
        persist_allowed=False,
        max_retention_seconds=0,
        local_quota_limit=20,
        local_quota_window_seconds=3600,
        attribution_required=True,
        notes=(
            "Uso estritamente auxiliar/legado; retenção persistente proibida (HOLD) e nunca "
            "admitido como autoridade financeira ou fallback automático."
        ),
        verified_datasets=frozenset(),
    ),
}


@dataclass(frozen=True)
class MarketCacheKey:
    source: str
    contract_version: str
    instrument: str
    field: str
    period: str
    adjustment: AdjustmentMode
    category: MarketSemanticCategory

    def canonical(self) -> str:
        policy = CATEGORY_FRESHNESS_POLICIES.get(self.category)
        if policy is None or not policy.public_cache_allowed:
            raise ValueError("SEMANTIC_CATEGORY_BLOCKED_FOR_PUBLIC_CACHE")
        if self.adjustment not in policy.admitted_adjustments:
            raise ValueError("INCOMPATIBLE_ADJUSTMENT_FOR_CATEGORY")
        parts = {
            "source": self.source.strip().upper(),
            "contract_version": self.contract_version.strip(),
            "instrument": self.instrument.strip().upper(),
            "field": self.field.strip().lower(),
            "period": self.period.strip().lower(),
            "adjustment": self.adjustment.value,
            "category": self.category.value,
        }
        if any(not v for v in parts.values()):
            raise ValueError("INVALID_CACHE_IDENTITY")
        return json.dumps(parts, sort_keys=True, separators=(",", ":"))


@dataclass(frozen=True)
class ProviderObservation:
    """Normalized observation returned by a provider adapter (exact Decimal text, never float)."""

    value_decimal: str
    currency: str | None
    reference_at: str
    payload: Mapping[str, Any] = field(default_factory=dict)
    etag: str | None = None
    last_modified: str | None = None
    provider_remaining: int | None = None
    provider_limit: int | None = None
    provider_reset_at: str | None = None

    def validate_decimal(self) -> str:
        text = str(self.value_decimal).strip()
        try:
            dec = Decimal(text)
        except InvalidOperation as exc:
            raise ValueError("INVALID_OBSERVATION_DECIMAL") from exc
        if not dec.is_finite():
            raise ValueError("INVALID_OBSERVATION_DECIMAL")
        return text


@dataclass(frozen=True)
class CachedMarketResult:
    state: CacheReadState
    source: str
    category: MarketSemanticCategory
    adjustment: AdjustmentMode
    contract_version: str
    value_decimal: str | None = None
    currency: str | None = None
    reference_at: str | None = None
    fetched_at: int | None = None
    expires_at: int | None = None
    retain_until: int | None = None
    persisted: bool = False
    from_cache: bool = False
    reason: str | None = None
    payload: Mapping[str, Any] = field(default_factory=dict)
    retention_rights: RetentionRightsState = RetentionRightsState.NOT_ADMITTED


class _CorruptCacheEntryError(Exception):
    """Internal signal raised when a persisted cache row fails integrity/JSON/Decimal checks."""


class _LiveCeilingExceededError(Exception):
    """Internal signal raised inside a write tx if live db+journal+wal+shm would breach max_store_bytes."""


_ZLIB_PAYLOAD_PREFIX = "zlib:"


def _encode_stored_payload(canonical_payload_json: str) -> str:
    """Losslessly compress large JSON payloads when compression strictly reduces stored bytes."""
    raw = canonical_payload_json.encode("utf-8")
    if len(raw) < 512:
        return canonical_payload_json
    compressed = zlib.compress(raw, level=6)
    encoded = _ZLIB_PAYLOAD_PREFIX + base64.b64encode(compressed).decode("ascii")
    return encoded if len(encoded) < len(raw) else canonical_payload_json


def _decode_stored_payload(stored_payload: str, *, max_decompressed_bytes: int) -> dict[str, Any]:
    """Decode plain JSON or bounded zlib-compressed payload; fail closed on any corruption."""
    if not isinstance(stored_payload, str):
        raise _CorruptCacheEntryError("INVALID_PAYLOAD_JSON")
    if stored_payload.startswith(_ZLIB_PAYLOAD_PREFIX):
        try:
            compressed = base64.b64decode(stored_payload[len(_ZLIB_PAYLOAD_PREFIX) :], validate=True)
            decompressor = zlib.decompressobj()
            raw = decompressor.decompress(compressed, max_decompressed_bytes + 1)
            if len(raw) > max_decompressed_bytes or decompressor.unconsumed_tail:
                raise _CorruptCacheEntryError("DECOMPRESSED_PAYLOAD_EXCEEDS_LIMIT")
            if not decompressor.eof or decompressor.unused_data:
                raise _CorruptCacheEntryError("INVALID_COMPRESSED_PAYLOAD")
            text = raw.decode("utf-8")
            payload = json.loads(text)
        except _CorruptCacheEntryError:
            raise
        except Exception as exc:
            raise _CorruptCacheEntryError("INVALID_COMPRESSED_PAYLOAD") from exc
    else:
        try:
            payload = json.loads(stored_payload)
        except (json.JSONDecodeError, TypeError, ValueError) as exc:
            raise _CorruptCacheEntryError("INVALID_PAYLOAD_JSON") from exc
    if not isinstance(payload, dict):
        raise _CorruptCacheEntryError("NON_OBJECT_PAYLOAD")
    return payload


def parse_retry_after_seconds(
    raw: str | int | None, *, now_epoch: int, max_seconds: int = 3600
) -> int | None:
    """Parse HTTP Retry-After header (delta-seconds or RFC 7231 HTTP-date) clamped safely."""
    if raw is None:
        return None
    if isinstance(raw, int):
        return max(1, min(raw, max_seconds))
    text = str(raw).strip()
    if not text:
        return None
    if text.isdigit():
        return max(1, min(int(text), max_seconds))
    try:
        dt = parsedate_to_datetime(text)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        delta = int(dt.timestamp()) - now_epoch
        return max(1, min(delta, max_seconds))
    except Exception:
        return None


def _compute_row_integrity_sha256(
    *,
    cache_key: str,
    source: str,
    contract_version: str,
    category: str,
    adjustment: str,
    value_decimal: str,
    currency: str | None,
    reference_at: str,
    fetched_at: int,
    expires_at: int,
    max_stale_until: int,
    retain_until: int,
    etag: str | None,
    last_modified: str | None,
    payload_json: str,
) -> str:
    material = json.dumps(
        [
            cache_key,
            source,
            contract_version,
            category,
            adjustment,
            value_decimal,
            currency,
            reference_at,
            fetched_at,
            expires_at,
            max_stale_until,
            retain_until,
            etag,
            last_modified,
            payload_json,
        ],
        separators=(",", ":"),
        ensure_ascii=False,
    ).encode("utf-8")
    return hashlib.sha256(material).hexdigest()


class GovernedMarketCacheStore:
    """Persistent SQLite-backed public market cache with strict rights, leases, purge, and capacity controls."""

    DEFAULT_MAX_STORE_BYTES = 256 * 1024 * 1024  # 256 MiB (SQLite + WAL + SHM + journal)
    DEFAULT_MAX_PAYLOAD_BYTES = 1 * 1024 * 1024  # 1 MiB per single observation payload
    CAPACITY_WARNING_RATIO = 0.80
    MIN_SCHEMA_PAGES = 12

    def __init__(
        self,
        db_path: Path,
        *,
        policies: Mapping[str, SourceRetentionPolicy] | None = None,
        category_policies: Mapping[MarketSemanticCategory, CategoryFreshnessPolicy] | None = None,
        now: Callable[[], int] = lambda: int(time.time()),
        lease_clock: Callable[[], float] = time.time,
        sleep: Callable[[float], None] = time.sleep,
        rng: random.Random | None = None,
        max_entries: int = 512,
        max_store_bytes: int = DEFAULT_MAX_STORE_BYTES,
        max_payload_bytes: int = DEFAULT_MAX_PAYLOAD_BYTES,
        retry_budget: int = 1,
        base_backoff_seconds: float = 0.05,
        max_backoff_seconds: float = 2.0,
        circuit_failure_threshold: int = 3,
        default_429_cooldown_seconds: int = 60,
        auth_block_cooldown_seconds: int = 300,
        lease_ttl_seconds: float = 15.0,
        lease_wait_timeout_seconds: float = 10.0,
        lease_poll_interval_seconds: float = 0.025,
        max_clock_backward_skew_seconds: int = 300,
    ) -> None:
        self.db_path = Path(db_path)
        self._policies = dict(policies or DEFAULT_SOURCE_RETENTION_POLICIES)
        self._category_policies = dict(category_policies or CATEGORY_FRESHNESS_POLICIES)
        self._now = now
        self._lease_clock = lease_clock
        self._sleep = sleep
        self._rng = rng or random.Random(0)
        self._max_entries = max(1, int(max_entries))
        self._max_store_bytes = int(max_store_bytes)
        if self._max_store_bytes < 32 * 1024:
            raise ValueError("MAX_STORE_BYTES_TOO_SMALL")
        self._max_payload_bytes = max(256, int(max_payload_bytes))
        self._retry_budget = max(0, int(retry_budget))
        self._base_backoff = max(0.0, float(base_backoff_seconds))
        self._max_backoff = max(self._base_backoff, float(max_backoff_seconds))
        self._circuit_threshold = max(1, int(circuit_failure_threshold))
        self._default_429_cooldown = max(1, int(default_429_cooldown_seconds))
        self._auth_block_cooldown = max(1, int(auth_block_cooldown_seconds))
        self._lease_ttl = max(0.05, float(lease_ttl_seconds))
        self._lease_wait_timeout = max(0.1, float(lease_wait_timeout_seconds))
        self._lease_poll_interval = max(0.005, float(lease_poll_interval_seconds))
        self._max_clock_backward_skew = max(0, int(max_clock_backward_skew_seconds))

        self._lock = threading.RLock()
        self._mem_locks: dict[str, threading.Lock] = {}
        self._mem_cache: dict[str, dict[str, Any]] = {}
        self._revoked_sources: set[str] = set()
        self._maintenance_stop = threading.Event()
        self._maintenance_thread: threading.Thread | None = None
        self._maintenance_error: str | None = None
        self.stats = {
            "hits": 0,
            "misses": 0,
            "stale_served": 0,
            "blocked": 0,
            "retries": 0,
            "incremental_304": 0,
            "corruption_detected": 0,
            "retention_purged": 0,
            "capacity_evicted": 0,
            "capacity_rejected": 0,
            "lease_waits": 0,
            "lease_takeovers": 0,
            "late_completions_fenced": 0,
        }
        self._page_size = 4096 if self._max_store_bytes >= 256 * 1024 else 1024
        self._max_page_count = self._compute_safe_max_page_count(
            self._max_store_bytes, self._page_size
        )
        self._journal_mode = "delete"

        self._db = sqlite3.connect(
            str(self.db_path),
            timeout=5.0,
            check_same_thread=False,
            isolation_level=None,
        )
        self._init_schema()
        self.purge_expired_retention(checkpoint_wal=True)

    @classmethod
    def _compute_safe_max_page_count(cls, max_store_bytes: int, page_size: int) -> int:
        """Reserve full worst-case SQLite rollback-journal headroom inside max_store_bytes.

        In DELETE journal mode, modifying up to N pages in a single atomic transaction writes at
        most `512 + N * (page_size + 8)` bytes to `-journal` while the DB holds up to
        `N * page_size` bytes. Keeping `max_page_count` strictly below half the physical ceiling
        minus journal header + sector alignment + 1-page safety margin guarantees that
        `db_bytes + journal_bytes <= max_store_bytes` throughout the entire transaction lifecycle.
        """
        journal_fixed_reserve = 512 + 4096 + page_size
        usable_for_pair = max(0, max_store_bytes - journal_fixed_reserve)
        return max(cls.MIN_SCHEMA_PAGES, usable_for_pair // (2 * page_size + 8))

    def start_retention_maintenance(self, *, interval_seconds: float = 3600.0) -> None:
        """Purge expired public observations while the process has no market reads."""
        if interval_seconds <= 0:
            raise ValueError("INVALID_MAINTENANCE_INTERVAL")
        with self._lock:
            if self._maintenance_thread is not None:
                return
            self._maintenance_stop.clear()

            def _maintain() -> None:
                while not self._maintenance_stop.wait(interval_seconds):
                    try:
                        self.purge_expired_retention(checkpoint_wal=True)
                        self._maintenance_error = None
                    except sqlite3.Error:
                        self._maintenance_error = "RETENTION_MAINTENANCE_FAILED"

            self._maintenance_thread = threading.Thread(
                target=_maintain, name="market-cache-retention", daemon=True
            )
            self._maintenance_thread.start()

    def _run_read(self, fn: Callable[[], Any]) -> Any:
        """Execute a short read query with bounded SQLITE_BUSY retry."""
        with self._lock:
            last_err: sqlite3.OperationalError | None = None
            for attempt in range(8):
                try:
                    return fn()
                except sqlite3.OperationalError as exc:
                    msg = str(exc).lower()
                    if "locked" in msg or "busy" in msg:
                        last_err = exc
                        time.sleep(0.01 * (attempt + 1))
                        continue
                    raise
            assert last_err is not None
            raise last_err

    def _exec_pragma_with_retry(self, sql: str) -> Any:
        def _run() -> Any:
            cur = self._db.execute(sql)
            return cur.fetchone()

        return self._run_read(_run)

    def _run_write_tx(self, fn: Callable[[], Any]) -> Any:
        """Execute a short atomic BEGIN IMMEDIATE transaction with bounded SQLITE_BUSY retry."""
        with self._lock:
            last_err: sqlite3.OperationalError | None = None
            for attempt in range(8):
                try:
                    self._db.execute("BEGIN IMMEDIATE")
                except sqlite3.OperationalError as exc:
                    msg = str(exc).lower()
                    if "locked" in msg or "busy" in msg:
                        last_err = exc
                        time.sleep(0.01 * (attempt + 1))
                        continue
                    raise
                try:
                    result = fn()
                    self._db.execute("COMMIT")
                    return result
                except sqlite3.OperationalError as exc:
                    try:
                        self._db.execute("ROLLBACK")
                    except sqlite3.Error:
                        pass
                    msg = str(exc).lower()
                    if "locked" in msg or "busy" in msg:
                        last_err = exc
                        time.sleep(0.01 * (attempt + 1))
                        continue
                    raise
                except Exception:
                    try:
                        self._db.execute("ROLLBACK")
                    except sqlite3.Error:
                        pass
                    raise
            assert last_err is not None
            raise last_err

    def _init_schema(self) -> None:
        self._exec_pragma_with_retry("PRAGMA busy_timeout=5000")
        page_count_row = self._exec_pragma_with_retry("PRAGMA page_count")
        existing_pages = int(page_count_row[0]) if page_count_row else 0
        if existing_pages == 0:
            self._exec_pragma_with_retry(f"PRAGMA page_size={self._page_size}")
            self._exec_pragma_with_retry("PRAGMA auto_vacuum=FULL")
        current_journal_row = self._exec_pragma_with_retry("PRAGMA journal_mode")
        current_journal = str(current_journal_row[0]).strip().lower() if current_journal_row else ""
        if current_journal != "delete":
            mode_row = self._exec_pragma_with_retry("PRAGMA journal_mode=DELETE")
            self._journal_mode = str(mode_row[0]).strip().lower() if mode_row else "delete"
        else:
            self._journal_mode = "delete"
        self._exec_pragma_with_retry("PRAGMA journal_size_limit=0")
        self._exec_pragma_with_retry("PRAGMA synchronous=NORMAL")

        def _create() -> None:
            self._db.execute(
                """
                CREATE TABLE IF NOT EXISTS market_cache_entries (
                    cache_key TEXT PRIMARY KEY,
                    source TEXT NOT NULL,
                    contract_version TEXT NOT NULL,
                    category TEXT NOT NULL,
                    adjustment TEXT NOT NULL,
                    value_decimal TEXT NOT NULL,
                    currency TEXT,
                    reference_at TEXT NOT NULL,
                    fetched_at INTEGER NOT NULL,
                    expires_at INTEGER NOT NULL,
                    max_stale_until INTEGER NOT NULL,
                    retain_until INTEGER NOT NULL,
                    etag TEXT,
                    last_modified TEXT,
                    payload_json TEXT NOT NULL,
                    payload_bytes INTEGER NOT NULL,
                    integrity_sha256 TEXT NOT NULL,
                    last_accessed INTEGER NOT NULL
                )
                """
            )
            self._db.execute(
                """
                CREATE INDEX IF NOT EXISTS ix_market_cache_source_contract
                ON market_cache_entries (source, contract_version)
                """
            )
            self._db.execute(
                """
                CREATE INDEX IF NOT EXISTS ix_market_cache_retain_until
                ON market_cache_entries (retain_until)
                """
            )
            self._db.execute(
                """
                CREATE TABLE IF NOT EXISTS market_source_budgets (
                    source TEXT PRIMARY KEY,
                    window_id INTEGER NOT NULL,
                    locally_observed_calls INTEGER NOT NULL,
                    consecutive_failures INTEGER NOT NULL,
                    circuit_open_until INTEGER NOT NULL,
                    circuit_reason TEXT,
                    provider_reported_remaining INTEGER,
                    provider_reported_limit INTEGER,
                    provider_reported_reset_at TEXT,
                    last_success_at INTEGER,
                    last_error_at INTEGER,
                    last_error_code TEXT,
                    revoked_at INTEGER
                )
                """
            )
            self._db.execute(
                """
                CREATE TABLE IF NOT EXISTS market_acquisition_leases (
                    cache_key TEXT PRIMARY KEY,
                    lease_token TEXT NOT NULL,
                    owner_pid INTEGER NOT NULL,
                    acquired_at REAL NOT NULL,
                    expires_at REAL NOT NULL
                )
                """
            )

        self._run_write_tx(_create)

        # Ensure auto_vacuum=FULL on reopened legacy stores so evictions shrink disk files immediately
        av_row = self._exec_pragma_with_retry("PRAGMA auto_vacuum")
        if av_row is not None and int(av_row[0]) != 1:
            self._exec_pragma_with_retry("PRAGMA auto_vacuum=FULL")
            self._run_read(lambda: self._db.execute("VACUUM"))

        ps_row = self._exec_pragma_with_retry("PRAGMA page_size")
        actual_page_size = int(ps_row[0]) if ps_row else self._page_size
        self._page_size = max(512, actual_page_size)
        self._max_page_count = self._compute_safe_max_page_count(
            self._max_store_bytes, self._page_size
        )
        self._exec_pragma_with_retry(f"PRAGMA max_page_count={self._max_page_count}")

    def close(self, *, checkpoint_wal: bool = False) -> None:
        self._maintenance_stop.set()
        if self._maintenance_thread is not None:
            self._maintenance_thread.join(timeout=5)
        with self._lock:
            if checkpoint_wal:
                try:
                    self._db.execute("PRAGMA wal_checkpoint(TRUNCATE)")
                except sqlite3.Error:
                    pass
            self._db.close()

    def _effective_persistence(
        self, src_policy: SourceRetentionPolicy, instrument: str
    ) -> tuple[bool, RetentionRightsState]:
        """Verify BOTH source-level AND dataset/instrument-level retention rights."""
        if not src_policy.persist_allowed:
            return False, src_policy.rights_state
        if src_policy.max_retention_seconds <= 0:
            return False, RetentionRightsState.PENDING_TERMS_VERIFICATION
        if src_policy.verified_datasets:
            norm_inst = instrument.strip().upper()
            if norm_inst not in src_policy.verified_datasets:
                return False, RetentionRightsState.PENDING_TERMS_VERIFICATION
        return True, src_policy.rights_state

    def measure_storage_bytes(self) -> dict[str, Any]:
        """Measure actual disk footprint of SQLite + WAL + SHM + journal files against max_store_bytes."""
        db_bytes = self.db_path.stat().st_size if self.db_path.exists() else 0
        wal_path = Path(f"{self.db_path}-wal")
        shm_path = Path(f"{self.db_path}-shm")
        journal_path = Path(f"{self.db_path}-journal")
        wal_bytes = wal_path.stat().st_size if wal_path.exists() else 0
        shm_bytes = shm_path.stat().st_size if shm_path.exists() else 0
        journal_bytes = journal_path.stat().st_size if journal_path.exists() else 0
        total = db_bytes + wal_bytes + shm_bytes + journal_bytes
        ratio = round(total / self._max_store_bytes, 4) if self._max_store_bytes > 0 else 0.0
        max_db_bytes = self._max_page_count * self._page_size
        return {
            "db_bytes": db_bytes,
            "wal_bytes": wal_bytes,
            "shm_bytes": shm_bytes,
            "journal_bytes": journal_bytes,
            "total_bytes": total,
            "max_store_bytes": self._max_store_bytes,
            "max_db_bytes": max_db_bytes,
            "journal_reserve_bytes": max(0, self._max_store_bytes - max_db_bytes),
            "page_size": self._page_size,
            "max_page_count": self._max_page_count,
            "journal_mode": self._journal_mode,
            "usage_ratio": ratio,
            "warning_active": ratio >= self.CAPACITY_WARNING_RATIO,
        }

    def purge_expired_retention(
        self, *, source: str | None = None, checkpoint_wal: bool = False
    ) -> int:
        """Transactionally purge records whose physical retention deadline has expired."""
        now = int(self._now())
        src = source.strip().upper() if source else None

        def _delete_expired() -> int:
            if src:
                cur = self._db.execute(
                    "DELETE FROM market_cache_entries WHERE source=? AND retain_until <= ?",
                    (src, now),
                )
            else:
                cur = self._db.execute(
                    "DELETE FROM market_cache_entries WHERE retain_until <= ?",
                    (now,),
                )
            return int(cur.rowcount or 0)

        deleted = self._run_write_tx(_delete_expired)
        with self._lock:
            for k in [
                k
                for k, v in self._mem_cache.items()
                if (src is None or v["source"] == src) and v["retain_until"] <= now
            ]:
                self._mem_cache.pop(k, None)
            self.stats["retention_purged"] += deleted
            if checkpoint_wal and deleted > 0:
                try:
                    self._db.execute("PRAGMA wal_checkpoint(TRUNCATE)")
                except sqlite3.Error:
                    pass
        return deleted

    def revoke_source(self, source: str, *, reason: str = "SOURCE_RIGHTS_REVOKED") -> int:
        """Immediately block a source and purge all persisted & in-memory entries for it."""
        src = source.strip().upper()
        now = int(self._now())

        def _revoke_tx() -> int:
            cur = self._db.execute(
                "DELETE FROM market_cache_entries WHERE source=?", (src,)
            )
            deleted = int(cur.rowcount or 0)
            row = self._db.execute(
                "SELECT source FROM market_source_budgets WHERE source=?", (src,)
            ).fetchone()
            if row is None:
                self._db.execute(
                    """
                    INSERT INTO market_source_budgets (
                        source, window_id, locally_observed_calls, consecutive_failures,
                        circuit_open_until, circuit_reason, last_error_at, last_error_code, revoked_at
                    ) VALUES (?, 0, 0, 1, ?, ?, ?, ?, ?)
                    """,
                    (src, now + 365 * 86400, reason, now, reason, now),
                )
            else:
                self._db.execute(
                    """
                    UPDATE market_source_budgets
                    SET circuit_open_until=?, circuit_reason=?, last_error_at=?, last_error_code=?, revoked_at=?
                    WHERE source=?
                    """,
                    (now + 365 * 86400, reason, now, reason, now, src),
                )
            return deleted

        deleted = self._run_write_tx(_revoke_tx)
        with self._lock:
            self._revoked_sources.add(src)
            for k in [k for k, v in self._mem_cache.items() if v["source"] == src]:
                self._mem_cache.pop(k, None)
        return deleted

    def _is_source_revoked(self, src: str) -> bool:
        def _query() -> bool:
            if src in self._revoked_sources:
                return True
            row = self._db.execute(
                "SELECT revoked_at FROM market_source_budgets WHERE source=?", (src,)
            ).fetchone()
            if row is not None and row[0] is not None:
                self._revoked_sources.add(src)
                return True
            return False

        return bool(self._run_read(_query))

    def invalidate_contract_version(self, source: str, obsolete_version: str) -> int:
        """Explicitly purge persisted & in-memory entries belonging to an obsolete contract version."""
        src = source.strip().upper()

        def _del() -> int:
            cur = self._db.execute(
                "DELETE FROM market_cache_entries WHERE source=? AND contract_version=?",
                (src, obsolete_version),
            )
            return int(cur.rowcount or 0)

        deleted = self._run_write_tx(_del)
        with self._lock:
            for k in [
                k
                for k, v in self._mem_cache.items()
                if v["source"] == src and v["contract_version"] == obsolete_version
            ]:
                self._mem_cache.pop(k, None)
        return deleted

    def get_source_diagnostics(self, source: str) -> dict[str, Any]:
        """Return honest local-vs-provider quota, circuit, capacity, and retention state for a source."""
        src = source.strip().upper()
        # Enforce physical retention purge on inspection so expired data never lingers on disk
        self.purge_expired_retention(source=src)

        policy = self._policies.get(src)
        now = int(self._now())
        def _diag_query() -> tuple[Any, int, int]:
            row = self._db.execute(
                """
                SELECT window_id, locally_observed_calls, consecutive_failures,
                       circuit_open_until, circuit_reason,
                       provider_reported_remaining, provider_reported_limit,
                       provider_reported_reset_at, last_success_at, last_error_at,
                       last_error_code, revoked_at
                FROM market_source_budgets WHERE source=?
                """,
                (src,),
            ).fetchone()
            persisted_count = self._db.execute(
                "SELECT count(*) FROM market_cache_entries WHERE source=?",
                (src,),
            ).fetchone()[0]
            persisted_payload_bytes = self._db.execute(
                "SELECT COALESCE(SUM(payload_bytes), 0) FROM market_cache_entries WHERE source=?",
                (src,),
            ).fetchone()[0]
            return row, persisted_count, persisted_payload_bytes

        row, persisted_count, persisted_payload_bytes = self._run_read(_diag_query)

        window_secs = policy.local_quota_window_seconds if policy else 3600
        current_window = now // window_secs
        local_calls = row[1] if (row and row[0] == current_window) else 0
        circuit_until = row[3] if row else 0
        revoked = (row is not None and row[11] is not None) or (src in self._revoked_sources)
        circuit_open = revoked or (circuit_until > now)
        rights_state = (
            RetentionRightsState.REVOKED.value
            if revoked
            else (policy.rights_state.value if policy else RetentionRightsState.NOT_ADMITTED.value)
        )
        return {
            "source": src,
            "retention_rights": rights_state,
            "persistence_allowed": bool(policy and policy.persist_allowed and not revoked),
            "verified_datasets": sorted(policy.verified_datasets) if policy else [],
            "persisted_entries": persisted_count,
            "persisted_payload_bytes": persisted_payload_bytes,
            "storage": self.measure_storage_bytes(),
            "quota": {
                "locally_observed_used": local_calls,
                "locally_observed_limit": policy.local_quota_limit if policy else 0,
                "locally_observed_window_seconds": window_secs,
                "provider_reported_remaining": row[5] if row else None,
                "provider_reported_limit": row[6] if row else None,
                "provider_reported_reset_at": row[7] if row else None,
            },
            "circuit": {
                "state": "OPEN" if circuit_open else "CLOSED",
                "open_until": circuit_until if circuit_open else None,
                "reason": row[4] if (row and circuit_open) else None,
                "consecutive_failures": row[2] if row else 0,
            },
            "last_success_at": row[8] if row else None,
            "last_error_at": row[9] if row else None,
            "last_error_code": row[10] if row else None,
            "retention_maintenance_error": self._maintenance_error,
        }

    def _try_acquire_lease(self, canonical_key: str) -> tuple[str | None, bool]:
        """Attempt atomic acquisition of a cross-process lease. Returns (token, was_takeover)."""
        lease_now = float(self._lease_clock())
        token = uuid4().hex
        pid = os.getpid()
        expires_at = lease_now + self._lease_ttl

        def _tx() -> tuple[str | None, bool]:
            row = self._db.execute(
                "SELECT lease_token, expires_at FROM market_acquisition_leases WHERE cache_key=?",
                (canonical_key,),
            ).fetchone()
            if row is not None and float(row[1]) > lease_now:
                return None, False
            was_takeover = row is not None
            self._db.execute(
                """
                INSERT OR REPLACE INTO market_acquisition_leases (
                    cache_key, lease_token, owner_pid, acquired_at, expires_at
                ) VALUES (?, ?, ?, ?, ?)
                """,
                (canonical_key, token, pid, lease_now, expires_at),
            )
            return token, was_takeover

        acquired, takeover = self._run_write_tx(_tx)
        if takeover:
            self.stats["lease_takeovers"] += 1
        return acquired, takeover

    def _release_lease(self, canonical_key: str, lease_token: str) -> None:
        def _tx() -> None:
            self._db.execute(
                "DELETE FROM market_acquisition_leases WHERE cache_key=? AND lease_token=?",
                (canonical_key, lease_token),
            )

        try:
            self._run_write_tx(_tx)
        except sqlite3.Error:
            pass

    def _has_active_lease(self, canonical_key: str) -> bool:
        lease_now = float(self._lease_clock())

        def _query() -> bool:
            row = self._db.execute(
                "SELECT expires_at FROM market_acquisition_leases WHERE cache_key=?",
                (canonical_key,),
            ).fetchone()
            return bool(row is not None and float(row[0]) > lease_now)

        return bool(self._run_read(_query))

    def read_or_fetch(
        self,
        key: MarketCacheKey,
        fetcher: Callable[[MarketCacheKey, Mapping[str, str | None]], ProviderObservation],
        *,
        allow_stale: bool = False,
        force_refresh: bool = False,
    ) -> CachedMarketResult:
        """Read from governed cache or perform single-flight bounded upstream fetch."""
        src = key.source.strip().upper()

        # 1. Validate semantic category & composite identity
        cat_policy = self._category_policies.get(key.category)
        if cat_policy is None or not cat_policy.public_cache_allowed:
            self.stats["blocked"] += 1
            return CachedMarketResult(
                state=CacheReadState.BLOCKED,
                source=src,
                category=key.category,
                adjustment=key.adjustment,
                contract_version=key.contract_version,
                reason="PUBLIC_OBSERVATION_CANNOT_CERTIFY_FINANCIAL_VALUE",
            )
        try:
            canonical_key = key.canonical()
        except ValueError as err:
            self.stats["blocked"] += 1
            return CachedMarketResult(
                state=CacheReadState.BLOCKED,
                source=src,
                category=key.category,
                adjustment=key.adjustment,
                contract_version=key.contract_version,
                reason=str(err),
            )

        # 2. Validate source policy, revocation, and dataset-level retention rights
        src_policy = self._policies.get(src)
        if src_policy is None or src_policy.rights_state is RetentionRightsState.NOT_ADMITTED:
            self.stats["blocked"] += 1
            return CachedMarketResult(
                state=CacheReadState.BLOCKED,
                source=src,
                category=key.category,
                adjustment=key.adjustment,
                contract_version=key.contract_version,
                reason="SOURCE_NOT_ADMITTED",
                retention_rights=RetentionRightsState.NOT_ADMITTED,
            )

        if self._is_source_revoked(src):
            self.stats["blocked"] += 1
            return CachedMarketResult(
                state=CacheReadState.BLOCKED,
                source=src,
                category=key.category,
                adjustment=key.adjustment,
                contract_version=key.contract_version,
                reason="SOURCE_RIGHTS_REVOKED",
                retention_rights=RetentionRightsState.REVOKED,
            )

        persist_allowed, effective_rights = self._effective_persistence(src_policy, key.instrument)

        # Purge any retention-expired records for this source before read/fetch
        self.purge_expired_retention(source=src)

        # 3. For memory-only sources, coordinate via in-process per-key lock;
        #    for persisted sources, coordinate via durable cross-process SQLite lease!
        if not persist_allowed:
            with self._lock:
                mem_lock = self._mem_locks.setdefault(canonical_key, threading.Lock())
            with mem_lock:
                return self._execute_locked_read_or_fetch(
                    canonical_key=canonical_key,
                    key=key,
                    src=src,
                    src_policy=src_policy,
                    cat_policy=cat_policy,
                    persist_allowed=False,
                    effective_rights=effective_rights,
                    fetcher=fetcher,
                    allow_stale=allow_stale,
                    force_refresh=force_refresh,
                    lease_token=None,
                )

        # Fast-path read for persisted entry (zero lease contention on fresh hits!)
        now = int(self._now())
        try:
            fast_existing = self._load_entry(
                canonical_key, key=key, persist_allowed=True, now=now
            )
        except _CorruptCacheEntryError:
            self._isolate_corrupt_entry(canonical_key, src, now)
            return CachedMarketResult(
                state=CacheReadState.UNAVAILABLE,
                source=src,
                category=key.category,
                adjustment=key.adjustment,
                contract_version=key.contract_version,
                reason="CACHE_ENTRY_CORRUPTED",
                retention_rights=effective_rights,
            )

        if (
            not force_refresh
            and fast_existing is not None
            and fast_existing["expires_at"] > now
            and fast_existing["retain_until"] > now
            and not self._clock_regressed_past_entry(now, fast_existing["fetched_at"])
        ):
            self.stats["hits"] += 1
            self._touch_entry(canonical_key, now, persist_allowed=True)
            return self._build_fresh_result(
                key=key, src=src, entry=fast_existing, from_cache=True, rights=effective_rights
            )

        # Acquire durable cross-process SQLite lease (with follower wait & abandonment recovery)
        wait_deadline = float(self._lease_clock()) + self._lease_wait_timeout
        lease_token: str | None = None
        waited_for_leader = False

        while True:
            lease_token, _ = self._try_acquire_lease(canonical_key)
            if lease_token is not None:
                break

            waited_for_leader = True
            self.stats["lease_waits"] += 1

            # Wait in short intervals while leader fetches (no SQLite lock held)
            if float(self._lease_clock()) >= wait_deadline:
                # Leader timed out from our wait budget; degrade or report unavailable
                return self._degrade_or_block(
                    gate_state=CacheReadState.UNAVAILABLE,
                    reason="LEASE_WAIT_TIMEOUT",
                    key=key,
                    src=src,
                    existing=fast_existing,
                    now=int(self._now()),
                    allow_stale=allow_stale,
                    rights=effective_rights,
                )

            self._sleep(self._lease_poll_interval)

            # Check if leader already committed a fresh observation
            now_poll = int(self._now())
            try:
                polled = self._load_entry(
                    canonical_key, key=key, persist_allowed=True, now=now_poll
                )
            except _CorruptCacheEntryError:
                self._isolate_corrupt_entry(canonical_key, src, now_poll)
                return CachedMarketResult(
                    state=CacheReadState.UNAVAILABLE,
                    source=src,
                    category=key.category,
                    adjustment=key.adjustment,
                    contract_version=key.contract_version,
                    reason="CACHE_ENTRY_CORRUPTED",
                    retention_rights=effective_rights,
                )

            if (
                not force_refresh
                and polled is not None
                and polled["expires_at"] > now_poll
                and polled["retain_until"] > now_poll
                and not self._clock_regressed_past_entry(now_poll, polled["fetched_at"])
            ):
                self.stats["hits"] += 1
                self._touch_entry(canonical_key, now_poll, persist_allowed=True)
                return self._build_fresh_result(
                    key=key, src=src, entry=polled, from_cache=True, rights=effective_rights
                )

            # If lease disappeared and circuit opened (e.g. leader hit 401/403/429), exit wait promptly
            if not self._has_active_lease(canonical_key):
                continue

        try:
            # Double-check after acquiring lease (leader may have just finished before we took over!)
            return self._execute_locked_read_or_fetch(
                canonical_key=canonical_key,
                key=key,
                src=src,
                src_policy=src_policy,
                cat_policy=cat_policy,
                persist_allowed=True,
                effective_rights=effective_rights,
                fetcher=fetcher,
                allow_stale=allow_stale,
                force_refresh=force_refresh and not waited_for_leader,
                lease_token=lease_token,
            )
        finally:
            self._release_lease(canonical_key, lease_token)

    def _clock_regressed_past_entry(self, now: int, fetched_at: int) -> bool:
        return now < (fetched_at - self._max_clock_backward_skew)

    def _execute_locked_read_or_fetch(
        self,
        *,
        canonical_key: str,
        key: MarketCacheKey,
        src: str,
        src_policy: SourceRetentionPolicy,
        cat_policy: CategoryFreshnessPolicy,
        persist_allowed: bool,
        effective_rights: RetentionRightsState,
        fetcher: Callable[[MarketCacheKey, Mapping[str, str | None]], ProviderObservation],
        allow_stale: bool,
        force_refresh: bool,
        lease_token: str | None,
    ) -> CachedMarketResult:
        now = int(self._now())
        try:
            existing = self._load_entry(
                canonical_key, key=key, persist_allowed=persist_allowed, now=now
            )
        except _CorruptCacheEntryError:
            self._isolate_corrupt_entry(canonical_key, src, now)
            return CachedMarketResult(
                state=CacheReadState.UNAVAILABLE,
                source=src,
                category=key.category,
                adjustment=key.adjustment,
                contract_version=key.contract_version,
                reason="CACHE_ENTRY_CORRUPTED",
                retention_rights=effective_rights,
            )

        # Re-check fresh hit (crucial when another instance/process finished just before we acquired lease)
        if (
            not force_refresh
            and existing is not None
            and existing["expires_at"] > now
            and existing["retain_until"] > now
            and not self._clock_regressed_past_entry(now, existing["fetched_at"])
        ):
            self.stats["hits"] += 1
            self._touch_entry(canonical_key, now, persist_allowed=persist_allowed)
            return self._build_fresh_result(
                key=key, src=src, entry=existing, from_cache=True, rights=effective_rights
            )

        self.stats["misses"] += 1

        # Reserve local quota & check circuit atomically (transaction closes BEFORE network I/O!)
        gate_state, gate_reason = self._check_and_reserve_budget(src, src_policy, now)
        if gate_state is not None:
            return self._degrade_or_block(
                gate_state=gate_state,
                reason=gate_reason or "BUDGET_OR_CIRCUIT_GATE",
                key=key,
                src=src,
                existing=existing,
                now=now,
                allow_stale=allow_stale,
                rights=effective_rights,
            )

        # Only populate conditional headers from a validated, non-retention-expired entry
        valid_conditional_base = (
            existing is not None
            and existing["retain_until"] > now
            and bool(existing.get("etag") or existing.get("last_modified"))
        )
        incremental_headers = {
            "etag": existing["etag"] if valid_conditional_base else None,
            "last_modified": existing["last_modified"] if valid_conditional_base else None,
            "since_reference": existing["reference_at"] if existing else None,
        }

        attempt = 0
        while True:
            try:
                obs = fetcher(key, incremental_headers)
                exact_dec = obs.validate_decimal()
                now_after = int(self._now())

                payload_json = json.dumps(dict(obs.payload), sort_keys=True, ensure_ascii=False)
                if len(payload_json.encode("utf-8")) > self._max_payload_bytes:
                    return CachedMarketResult(
                        state=CacheReadState.UNAVAILABLE,
                        source=src,
                        category=key.category,
                        adjustment=key.adjustment,
                        contract_version=key.contract_version,
                        reason="PAYLOAD_EXCEEDS_MAX_BYTES",
                        retention_rights=effective_rights,
                    )

                self._record_success(src, obs, now_after)
                stored, store_error = self._store_entry(
                    canonical_key=canonical_key,
                    key=key,
                    src=src,
                    src_policy=src_policy,
                    cat_policy=cat_policy,
                    persist_allowed=persist_allowed,
                    value_decimal=exact_dec,
                    obs=obs,
                    payload_json=payload_json,
                    now=now_after,
                    expected_lease_token=lease_token,
                )
                if stored is None:
                    if store_error == "SOURCE_RIGHTS_REVOKED" or self._is_source_revoked(src):
                        return CachedMarketResult(
                            state=CacheReadState.BLOCKED,
                            source=src,
                            category=key.category,
                            adjustment=key.adjustment,
                            contract_version=key.contract_version,
                            reason="SOURCE_RIGHTS_REVOKED",
                            retention_rights=RetentionRightsState.REVOKED,
                        )
                    if store_error == "STORAGE_CAPACITY_EXCEEDED":
                        self.stats["capacity_rejected"] += 1
                        return CachedMarketResult(
                            state=CacheReadState.UNAVAILABLE,
                            source=src,
                            category=key.category,
                            adjustment=key.adjustment,
                            contract_version=key.contract_version,
                            reason="STORAGE_CAPACITY_EXCEEDED",
                            retention_rights=effective_rights,
                        )
                    # Late-completion fencing: another process took over our expired lease!
                    self.stats["late_completions_fenced"] += 1
                    winner = self._safe_load_non_corrupt(canonical_key, key, persist_allowed, now_after)
                    if winner is not None and winner["expires_at"] > now_after:
                        return self._build_fresh_result(
                            key=key, src=src, entry=winner, from_cache=True, rights=effective_rights
                        )
                    return CachedMarketResult(
                        state=CacheReadState.UNAVAILABLE,
                        source=src,
                        category=key.category,
                        adjustment=key.adjustment,
                        contract_version=key.contract_version,
                        reason="LEASE_LOST_LATE_COMPLETION",
                        retention_rights=effective_rights,
                    )

                return self._build_fresh_result(
                    key=key, src=src, entry=stored, from_cache=False, rights=effective_rights
                )
            except ProviderFetchError as err:
                now_err = int(self._now())

                # P1: Conditional HTTP 304 MUST have a verifiable validator tied to the cached entry
                # and must NEVER extend past physical retain_until
                if err.kind is ProviderFetchErrorKind.NOT_MODIFIED:
                    validator_matches = (
                        valid_conditional_base
                        and err.conditional_request_sent is True
                        and existing is not None
                        and existing["retain_until"] > now_err
                        and (
                            err.response_etag is None
                            or (existing.get("etag") is not None and err.response_etag == existing["etag"])
                        )
                        and (
                            err.response_last_modified is None
                            or (
                                existing.get("last_modified") is not None
                                and err.response_last_modified == existing["last_modified"]
                            )
                        )
                    )
                    if not validator_matches:
                        self._record_failure(
                            src,
                            err,
                            now_err,
                            open_circuit_seconds=None,
                            reason="UNGROUNDED_304_NOT_MODIFIED",
                        )
                        return CachedMarketResult(
                            state=CacheReadState.UNAVAILABLE,
                            source=src,
                            category=key.category,
                            adjustment=key.adjustment,
                            contract_version=key.contract_version,
                            reason="UNGROUNDED_304_NOT_MODIFIED",
                            retention_rights=effective_rights,
                        )

                    self.stats["incremental_304"] += 1
                    refreshed = self._extend_existing_freshness(
                        canonical_key=canonical_key,
                        key=key,
                        existing=existing,
                        persist_allowed=persist_allowed,
                        cat_policy=cat_policy,
                        now=now_err,
                        expected_lease_token=lease_token,
                    )
                    if refreshed is None:
                        if self._is_source_revoked(src):
                            return CachedMarketResult(
                                state=CacheReadState.BLOCKED,
                                source=src,
                                category=key.category,
                                adjustment=key.adjustment,
                                contract_version=key.contract_version,
                                reason="SOURCE_RIGHTS_REVOKED",
                                retention_rights=RetentionRightsState.REVOKED,
                            )
                        self.stats["late_completions_fenced"] += 1
                        return CachedMarketResult(
                            state=CacheReadState.UNAVAILABLE,
                            source=src,
                            category=key.category,
                            adjustment=key.adjustment,
                            contract_version=key.contract_version,
                            reason="LEASE_LOST_LATE_COMPLETION",
                            retention_rights=effective_rights,
                        )
                    self._record_success(src, None, now_err)
                    return self._build_fresh_result(
                        key=key,
                        src=src,
                        entry=refreshed,
                        from_cache=True,
                        rights=effective_rights,
                        reason="INCREMENTAL_NOT_MODIFIED",
                    )

                # Auth / Rights failures -> immediate BLOCKED (zero retry, zero stale fallback!)
                if err.kind in (ProviderFetchErrorKind.UNAUTHORIZED, ProviderFetchErrorKind.FORBIDDEN):
                    self._record_failure(
                        src,
                        err,
                        now_err,
                        open_circuit_seconds=self._auth_block_cooldown,
                        reason=err.kind.value,
                    )
                    self.stats["blocked"] += 1
                    return CachedMarketResult(
                        state=CacheReadState.BLOCKED,
                        source=src,
                        category=key.category,
                        adjustment=key.adjustment,
                        contract_version=key.contract_version,
                        reason=err.kind.value,
                        retention_rights=effective_rights,
                    )

                # HTTP 429 -> honor Retry-After, open circuit breaker, NEVER retry immediately
                if err.kind is ProviderFetchErrorKind.RATE_LIMITED:
                    cooldown = (
                        parse_retry_after_seconds(err.retry_after, now_epoch=now_err)
                        or self._default_429_cooldown
                    )
                    self._record_failure(
                        src,
                        err,
                        now_err,
                        open_circuit_seconds=cooldown,
                        reason="HTTP_429_RATE_LIMITED",
                    )
                    return self._degrade_or_block(
                        gate_state=CacheReadState.UNAVAILABLE,
                        reason="HTTP_429_RATE_LIMITED",
                        key=key,
                        src=src,
                        existing=existing,
                        now=now_err,
                        allow_stale=allow_stale,
                        rights=effective_rights,
                    )

                # Transient TIMEOUT / SERVER_ERROR: bounded retry budget with backoff + jitter
                is_transient = err.kind in (
                    ProviderFetchErrorKind.TIMEOUT,
                    ProviderFetchErrorKind.SERVER_ERROR,
                )
                if is_transient and attempt < self._retry_budget:
                    attempt += 1
                    delay = min(
                        self._max_backoff,
                        self._base_backoff * (2 ** (attempt - 1))
                        + self._rng.uniform(0.0, self._base_backoff),
                    )
                    if delay > 0:
                        self._sleep(delay)
                    retry_gate, retry_reason = self._check_and_reserve_budget(
                        src, src_policy, int(self._now())
                    )
                    if retry_gate is not None:
                        return self._degrade_or_block(
                            gate_state=retry_gate,
                            reason=retry_reason or "LOCAL_QUOTA_EXHAUSTED",
                            key=key,
                            src=src,
                            existing=existing,
                            now=int(self._now()),
                            allow_stale=allow_stale,
                            rights=effective_rights,
                        )
                    self.stats["retries"] += 1
                    continue

                self._record_failure(
                    src, err, now_err, open_circuit_seconds=None, reason=err.kind.value
                )
                return self._degrade_or_block(
                    gate_state=CacheReadState.UNAVAILABLE,
                    reason=err.kind.value,
                    key=key,
                    src=src,
                    existing=existing,
                    now=now_err,
                    allow_stale=allow_stale,
                    rights=effective_rights,
                )

    def _build_fresh_result(
        self,
        *,
        key: MarketCacheKey,
        src: str,
        entry: dict[str, Any],
        from_cache: bool,
        rights: RetentionRightsState,
        reason: str | None = None,
    ) -> CachedMarketResult:
        return CachedMarketResult(
            state=CacheReadState.FRESH,
            source=src,
            category=key.category,
            adjustment=key.adjustment,
            contract_version=key.contract_version,
            value_decimal=entry["value_decimal"],
            currency=entry["currency"],
            reference_at=entry["reference_at"],
            fetched_at=entry["fetched_at"],
            expires_at=entry["expires_at"],
            retain_until=entry["retain_until"],
            persisted=entry["persisted"],
            from_cache=from_cache,
            reason=reason,
            payload=entry["payload"],
            retention_rights=rights,
        )

    def _degrade_or_block(
        self,
        *,
        gate_state: CacheReadState,
        reason: str,
        key: MarketCacheKey,
        src: str,
        existing: dict[str, Any] | None,
        now: int,
        allow_stale: bool,
        rights: RetentionRightsState,
    ) -> CachedMarketResult:
        if (
            gate_state is not CacheReadState.BLOCKED
            and allow_stale
            and existing is not None
            and existing["max_stale_until"] >= now
            and existing["retain_until"] > now
            and not self._clock_regressed_past_entry(now, existing["fetched_at"])
        ):
            self.stats["stale_served"] += 1
            return CachedMarketResult(
                state=CacheReadState.STALE,
                source=src,
                category=key.category,
                adjustment=key.adjustment,
                contract_version=key.contract_version,
                value_decimal=existing["value_decimal"],
                currency=existing["currency"],
                reference_at=existing["reference_at"],
                fetched_at=existing["fetched_at"],
                expires_at=existing["expires_at"],
                retain_until=existing["retain_until"],
                persisted=existing["persisted"],
                from_cache=True,
                reason=reason,
                payload=existing["payload"],
                retention_rights=rights,
            )
        if gate_state is CacheReadState.BLOCKED:
            self.stats["blocked"] += 1
        return CachedMarketResult(
            state=gate_state,
            source=src,
            category=key.category,
            adjustment=key.adjustment,
            contract_version=key.contract_version,
            reason=reason,
            retention_rights=rights,
        )

    def _isolate_corrupt_entry(self, canonical_key: str, src: str, now: int) -> None:
        """Delete corrupt row and record diagnostic error without crashing consumer."""
        self.stats["corruption_detected"] += 1
        try:
            def _clean() -> None:
                self._db.execute(
                    "DELETE FROM market_cache_entries WHERE cache_key=?", (canonical_key,)
                )
                row = self._db.execute(
                    "SELECT source FROM market_source_budgets WHERE source=?", (src,)
                ).fetchone()
                if row is not None:
                    self._db.execute(
                        "UPDATE market_source_budgets SET last_error_at=?, last_error_code=? WHERE source=?",
                        (now, "CACHE_ENTRY_CORRUPTED", src),
                    )

            self._run_write_tx(_clean)
        except sqlite3.Error:
            pass

    def _safe_load_non_corrupt(
        self, canonical_key: str, key: MarketCacheKey, persist_allowed: bool, now: int
    ) -> dict[str, Any] | None:
        try:
            return self._load_entry(canonical_key, key=key, persist_allowed=persist_allowed, now=now)
        except _CorruptCacheEntryError:
            return None

    def _load_entry(
        self,
        canonical_key: str,
        *,
        key: MarketCacheKey,
        persist_allowed: bool,
        now: int,
    ) -> dict[str, Any] | None:
        with self._lock:
            if not persist_allowed:
                mem = self._mem_cache.get(canonical_key)
                if mem is None or mem["retain_until"] <= now:
                    return None
                return mem
            try:
                row = self._run_read(
                    lambda: self._db.execute(
                        """
                        SELECT source, contract_version, category, adjustment,
                               value_decimal, currency, reference_at,
                               fetched_at, expires_at, max_stale_until, retain_until,
                               etag, last_modified, payload_json, integrity_sha256
                        FROM market_cache_entries WHERE cache_key=?
                        """,
                        (canonical_key,),
                    ).fetchone()
                )
            except sqlite3.DatabaseError as exc:
                raise _CorruptCacheEntryError("SQLITE_DATABASE_ERROR") from exc

            if row is None:
                return None

            (
                r_source,
                r_contract,
                r_cat,
                r_adj,
                r_val,
                r_cur,
                r_ref,
                r_fetched,
                r_expires,
                r_max_stale,
                r_retain,
                r_etag,
                r_last_mod,
                r_payload_json,
                r_sha,
            ) = row

            # Fail-closed validation of metadata, Decimal, JSON, and SHA-256 integrity
            if (
                r_source != key.source.strip().upper()
                or r_contract != key.contract_version.strip()
                or r_cat != key.category.value
                or r_adj != key.adjustment.value
            ):
                raise _CorruptCacheEntryError("ROW_IDENTITY_MISMATCH")

            try:
                dec = Decimal(str(r_val))
                if not dec.is_finite():
                    raise _CorruptCacheEntryError("NON_FINITE_DECIMAL")
            except (InvalidOperation, TypeError, ValueError) as exc:
                raise _CorruptCacheEntryError("INVALID_DECIMAL") from exc

            payload = _decode_stored_payload(
                r_payload_json, max_decompressed_bytes=self._max_payload_bytes
            )

            expected_sha = _compute_row_integrity_sha256(
                cache_key=canonical_key,
                source=r_source,
                contract_version=r_contract,
                category=r_cat,
                adjustment=r_adj,
                value_decimal=str(r_val),
                currency=r_cur,
                reference_at=r_ref,
                fetched_at=int(r_fetched),
                expires_at=int(r_expires),
                max_stale_until=int(r_max_stale),
                retain_until=int(r_retain),
                etag=r_etag,
                last_modified=r_last_mod,
                payload_json=r_payload_json,
            )
            if r_sha != expected_sha:
                raise _CorruptCacheEntryError("INTEGRITY_CHECKSUM_MISMATCH")

            if int(r_retain) <= now:
                return None

            return {
                "source": r_source,
                "contract_version": r_contract,
                "value_decimal": str(r_val),
                "currency": r_cur,
                "reference_at": r_ref,
                "fetched_at": int(r_fetched),
                "expires_at": int(r_expires),
                "max_stale_until": int(r_max_stale),
                "retain_until": int(r_retain),
                "etag": r_etag,
                "last_modified": r_last_mod,
                "payload": payload,
                "persisted": True,
            }

    def _touch_entry(self, canonical_key: str, now: int, *, persist_allowed: bool) -> None:
        if not persist_allowed:
            with self._lock:
                if canonical_key in self._mem_cache:
                    self._mem_cache[canonical_key]["last_accessed"] = now
            return

        def _tx() -> None:
            self._db.execute(
                "UPDATE market_cache_entries SET last_accessed=? WHERE cache_key=?",
                (now, canonical_key),
            )

        try:
            self._run_write_tx(_tx)
        except sqlite3.Error:
            pass

    def _store_entry(
        self,
        *,
        canonical_key: str,
        key: MarketCacheKey,
        src: str,
        src_policy: SourceRetentionPolicy,
        cat_policy: CategoryFreshnessPolicy,
        persist_allowed: bool,
        value_decimal: str,
        obs: ProviderObservation,
        payload_json: str,
        now: int,
        expected_lease_token: str | None,
    ) -> tuple[dict[str, Any] | None, str | None]:
        max_ret = (
            src_policy.max_retention_seconds
            if (persist_allowed and src_policy.max_retention_seconds > 0)
            else cat_policy.max_stale_seconds
        )
        ttl = min(cat_policy.ttl_seconds, max_ret)
        max_stale = min(cat_policy.max_stale_seconds, max_ret)
        expires_at = now + ttl
        max_stale_until = now + max_stale
        retain_until = now + max_ret

        entry = {
            "source": src,
            "contract_version": key.contract_version,
            "value_decimal": value_decimal,
            "currency": obs.currency,
            "reference_at": obs.reference_at,
            "fetched_at": now,
            "expires_at": expires_at,
            "max_stale_until": max_stale_until,
            "retain_until": retain_until,
            "etag": obs.etag,
            "last_modified": obs.last_modified,
            "payload": dict(obs.payload),
            "last_accessed": now,
            "persisted": persist_allowed,
        }

        if not persist_allowed:
            with self._lock:
                if self._is_source_revoked(src):
                    return None, "SOURCE_RIGHTS_REVOKED"
                self._mem_cache[canonical_key] = entry
                if len(self._mem_cache) > self._max_entries:
                    oldest_key = min(self._mem_cache, key=lambda k: self._mem_cache[k]["last_accessed"])
                    self._mem_cache.pop(oldest_key, None)
            return entry, None

        stored_payload_json = _encode_stored_payload(payload_json)
        payload_bytes = len(stored_payload_json.encode("utf-8"))
        max_db_bytes = self._max_page_count * self._page_size
        # Fail fast if a single stored payload cannot physically fit inside the journal-reserved DB budget
        if payload_bytes >= max_db_bytes:
            return None, "STORAGE_CAPACITY_EXCEEDED"

        integrity_sha = _compute_row_integrity_sha256(
            cache_key=canonical_key,
            source=src,
            contract_version=key.contract_version,
            category=key.category.value,
            adjustment=key.adjustment.value,
            value_decimal=value_decimal,
            currency=obs.currency,
            reference_at=obs.reference_at,
            fetched_at=now,
            expires_at=expires_at,
            max_stale_until=max_stale_until,
            retain_until=retain_until,
            etag=obs.etag,
            last_modified=obs.last_modified,
            payload_json=stored_payload_json,
        )

        usable_page_bytes = max(512, self._page_size - 64)
        estimated_pages = max(1, (payload_bytes + 512 + usable_page_bytes - 1) // usable_page_bytes) + 2

        def _evict_one_victim(*, include_self: bool = False) -> bool:
            def _evict_tx() -> bool:
                if include_self:
                    cur = self._db.execute(
                        "DELETE FROM market_cache_entries WHERE cache_key=?",
                        (canonical_key,),
                    )
                    return int(cur.rowcount or 0) > 0
                victim = self._db.execute(
                    """
                    SELECT cache_key FROM market_cache_entries
                    WHERE cache_key != ?
                    ORDER BY last_accessed ASC LIMIT 1
                    """,
                    (canonical_key,),
                ).fetchone()
                if victim is None:
                    return False
                self._db.execute("DELETE FROM market_cache_entries WHERE cache_key=?", (victim[0],))
                return True

            evicted = bool(self._run_write_tx(_evict_tx))
            if evicted and not include_self:
                self.stats["capacity_evicted"] += 1
            return evicted

        # Preventive pre-eviction in separate small transactions BEFORE inserting so DELETE + INSERT
        # never combine into a single oversized rollback journal!
        for _ in range(self._max_entries + 4):
            def _active_pages_query() -> int:
                pc = self._db.execute("PRAGMA page_count").fetchone()
                fc = self._db.execute("PRAGMA freelist_count").fetchone()
                return (int(pc[0]) if pc else 0) - (int(fc[0]) if fc else 0)

            active_pages = int(self._run_read(_active_pages_query))
            if active_pages + estimated_pages <= self._max_page_count:
                break
            if not _evict_one_victim(include_self=False):
                break

        def _tx() -> str:
            # Revocation may commit while the provider call is in flight.
            rights_row = self._db.execute(
                "SELECT revoked_at FROM market_source_budgets WHERE source=?", (src,)
            ).fetchone()
            if rights_row is not None and rights_row[0] is not None:
                return "SOURCE_RIGHTS_REVOKED"
            # Fencing check: refuse write if lease was lost to a newer winner
            if expected_lease_token is not None:
                lease_row = self._db.execute(
                    "SELECT lease_token FROM market_acquisition_leases WHERE cache_key=?",
                    (canonical_key,),
                ).fetchone()
                if lease_row is None or lease_row[0] != expected_lease_token:
                    return "LEASE_LOST_LATE_COMPLETION"

            self._db.execute(
                """
                INSERT OR REPLACE INTO market_cache_entries (
                    cache_key, source, contract_version, category, adjustment,
                    value_decimal, currency, reference_at, fetched_at, expires_at,
                    max_stale_until, retain_until, etag, last_modified,
                    payload_json, payload_bytes, integrity_sha256, last_accessed
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    canonical_key,
                    src,
                    key.contract_version,
                    key.category.value,
                    key.adjustment.value,
                    value_decimal,
                    obs.currency,
                    obs.reference_at,
                    now,
                    expires_at,
                    max_stale_until,
                    retain_until,
                    obs.etag,
                    obs.last_modified,
                    stored_payload_json,
                    payload_bytes,
                    integrity_sha,
                    now,
                ),
            )
            # Enforce entry count ceiling
            count = self._db.execute("SELECT count(*) FROM market_cache_entries").fetchone()[0]
            if count > self._max_entries:
                excess = count - self._max_entries
                cur = self._db.execute(
                    """
                    DELETE FROM market_cache_entries WHERE cache_key IN (
                        SELECT cache_key FROM market_cache_entries
                        WHERE cache_key != ?
                        ORDER BY last_accessed ASC LIMIT ?
                    )
                    """,
                    (canonical_key, excess),
                )
                self.stats["capacity_evicted"] += int(cur.rowcount or 0)

            # Live pre-COMMIT physical ceiling guard: includes db + active rollback journal + wal + shm
            if self.measure_storage_bytes()["total_bytes"] > self._max_store_bytes:
                raise _LiveCeilingExceededError()

            # Release lease atomically inside the same commit so followers see the fresh row immediately
            if expected_lease_token is not None:
                self._db.execute(
                    "DELETE FROM market_acquisition_leases WHERE cache_key=? AND lease_token=?",
                    (canonical_key, expected_lease_token),
                )
            return "OK"

        status = "STORAGE_CAPACITY_EXCEEDED"
        for _ in range(self._max_entries + 4):
            try:
                status = self._run_write_tx(_tx)
                break
            except _LiveCeilingExceededError:
                if _evict_one_victim(include_self=False):
                    continue
                return None, "STORAGE_CAPACITY_EXCEEDED"
            except sqlite3.OperationalError as exc:
                msg = str(exc).lower()
                if "full" in msg:
                    # Evict oldest LRU entry in a committed transaction so auto_vacuum=FULL frees OS pages
                    if _evict_one_victim(include_self=False):
                        continue
                    return None, "STORAGE_CAPACITY_EXCEEDED"
                raise

        if status != "OK":
            return None, status

        # Post-commit physical ceiling verification across SQLite + WAL + SHM + journal
        while self.measure_storage_bytes()["total_bytes"] > self._max_store_bytes:
            if _evict_one_victim(include_self=False):
                continue
            # Even alone on disk, this entry exceeds the configured physical ceiling -> roll back cleanly
            _evict_one_victim(include_self=True)
            return None, "STORAGE_CAPACITY_EXCEEDED"

        return entry, None

    def _extend_existing_freshness(
        self,
        *,
        canonical_key: str,
        key: MarketCacheKey,
        existing: dict[str, Any],
        persist_allowed: bool,
        cat_policy: CategoryFreshnessPolicy,
        now: int,
        expected_lease_token: str | None,
    ) -> dict[str, Any] | None:
        # Never extend freshness or max_stale beyond original physical retain_until!
        retain_until = existing["retain_until"]
        expires_at = min(now + cat_policy.ttl_seconds, retain_until)
        max_stale_until = min(now + cat_policy.max_stale_seconds, retain_until)
        updated = {
            **existing,
            "fetched_at": now,
            "expires_at": expires_at,
            "max_stale_until": max_stale_until,
            "last_accessed": now,
        }
        if not persist_allowed:
            with self._lock:
                if self._is_source_revoked(existing["source"]):
                    return None
                self._mem_cache[canonical_key] = updated
            return updated

        payload_json = json.dumps(dict(existing["payload"]), sort_keys=True, ensure_ascii=False)
        stored_payload_json = _encode_stored_payload(payload_json)
        integrity_sha = _compute_row_integrity_sha256(
            cache_key=canonical_key,
            source=existing["source"],
            contract_version=existing["contract_version"],
            category=key.category.value,
            adjustment=key.adjustment.value,
            value_decimal=existing["value_decimal"],
            currency=existing["currency"],
            reference_at=existing["reference_at"],
            fetched_at=now,
            expires_at=expires_at,
            max_stale_until=max_stale_until,
            retain_until=retain_until,
            etag=existing["etag"],
            last_modified=existing["last_modified"],
            payload_json=stored_payload_json,
        )

        def _tx() -> bool:
            rights_row = self._db.execute(
                "SELECT revoked_at FROM market_source_budgets WHERE source=?",
                (existing["source"],),
            ).fetchone()
            if rights_row is not None and rights_row[0] is not None:
                return False
            if expected_lease_token is not None:
                lease_row = self._db.execute(
                    "SELECT lease_token FROM market_acquisition_leases WHERE cache_key=?",
                    (canonical_key,),
                ).fetchone()
                if lease_row is None or lease_row[0] != expected_lease_token:
                    return False

            self._db.execute(
                """
                UPDATE market_cache_entries
                SET fetched_at=?, expires_at=?, max_stale_until=?, integrity_sha256=?, last_accessed=?
                WHERE cache_key=?
                """,
                (now, expires_at, max_stale_until, integrity_sha, now, canonical_key),
            )
            if expected_lease_token is not None:
                self._db.execute(
                    "DELETE FROM market_acquisition_leases WHERE cache_key=? AND lease_token=?",
                    (canonical_key, expected_lease_token),
                )
            return True

        committed = self._run_write_tx(_tx)
        return updated if committed else None

    def _check_and_reserve_budget(
        self, src: str, src_policy: SourceRetentionPolicy, now: int
    ) -> tuple[CacheReadState | None, str | None]:
        window_id = now // src_policy.local_quota_window_seconds

        def _tx() -> tuple[CacheReadState | None, str | None]:
            row = self._db.execute(
                """
                SELECT window_id, locally_observed_calls, consecutive_failures,
                       circuit_open_until, circuit_reason, revoked_at
                FROM market_source_budgets WHERE source=?
                """,
                (src,),
            ).fetchone()
            if row is not None and row[5] is not None:
                return CacheReadState.BLOCKED, "SOURCE_RIGHTS_REVOKED"

            calls = row[1] if (row and row[0] == window_id) else 0
            consec = row[2] if row else 0
            circuit_until = row[3] if row else 0
            circuit_reason = row[4] if row else None

            if circuit_until > now:
                is_auth_block = circuit_reason in (
                    ProviderFetchErrorKind.UNAUTHORIZED.value,
                    ProviderFetchErrorKind.FORBIDDEN.value,
                )
                return (
                    CacheReadState.BLOCKED if is_auth_block else CacheReadState.UNAVAILABLE,
                    circuit_reason or "CIRCUIT_OPEN",
                )

            if calls >= src_policy.local_quota_limit:
                return CacheReadState.UNAVAILABLE, "LOCAL_QUOTA_EXHAUSTED"

            if row is None:
                self._db.execute(
                    """
                    INSERT INTO market_source_budgets (
                        source, window_id, locally_observed_calls, consecutive_failures,
                        circuit_open_until, circuit_reason
                    ) VALUES (?, ?, ?, ?, 0, NULL)
                    """,
                    (src, window_id, 1, 0),
                )
            else:
                self._db.execute(
                    """
                    UPDATE market_source_budgets
                    SET window_id=?, locally_observed_calls=?, consecutive_failures=?
                    WHERE source=?
                    """,
                    (window_id, calls + 1, consec, src),
                )
            return None, None

        return self._run_write_tx(_tx)

    def _record_success(self, src: str, obs: ProviderObservation | None, now: int) -> None:
        def _tx() -> None:
            self._db.execute(
                """
                UPDATE market_source_budgets
                SET consecutive_failures=0, circuit_open_until=0, circuit_reason=NULL,
                    last_success_at=?,
                    provider_reported_remaining=COALESCE(?, provider_reported_remaining),
                    provider_reported_limit=COALESCE(?, provider_reported_limit),
                    provider_reported_reset_at=COALESCE(?, provider_reported_reset_at)
                WHERE source=? AND revoked_at IS NULL
                """,
                (
                    now,
                    obs.provider_remaining if obs else None,
                    obs.provider_limit if obs else None,
                    obs.provider_reset_at if obs else None,
                    src,
                ),
            )

        self._run_write_tx(_tx)

    def _record_failure(
        self,
        src: str,
        err: ProviderFetchError,
        now: int,
        *,
        open_circuit_seconds: int | None,
        reason: str,
    ) -> None:
        def _tx() -> None:
            row = self._db.execute(
                "SELECT consecutive_failures, circuit_open_until FROM market_source_budgets WHERE source=?",
                (src,),
            ).fetchone()
            consec = (row[0] if row else 0) + 1
            circuit_until = row[1] if row else 0
            circuit_reason: str | None = None

            if open_circuit_seconds is not None:
                circuit_until = now + open_circuit_seconds
                circuit_reason = reason
            elif consec >= self._circuit_threshold:
                circuit_until = now + self._default_429_cooldown
                circuit_reason = f"CIRCUIT_OPEN_{reason}"

            self._db.execute(
                """
                UPDATE market_source_budgets
                SET consecutive_failures=?,
                    circuit_open_until=?,
                    circuit_reason=COALESCE(?, circuit_reason),
                    last_error_at=?,
                    last_error_code=?,
                    provider_reported_remaining=COALESCE(?, provider_reported_remaining),
                    provider_reported_limit=COALESCE(?, provider_reported_limit),
                    provider_reported_reset_at=COALESCE(?, provider_reported_reset_at)
                WHERE source=?
                """,
                (
                    consec,
                    circuit_until,
                    circuit_reason,
                    now,
                    reason,
                    err.provider_remaining,
                    err.provider_limit,
                    err.provider_reset_at,
                    src,
                ),
            )

        self._run_write_tx(_tx)

"""Explicit internal acquisition of bounded public SGS 1 windows."""
from datetime import date, datetime, timedelta, timezone
from threading import Lock
from uuid import uuid4
from zoneinfo import ZoneInfo

from sqlalchemy import text

from backend.application.ports.external_observation_provider import ExternalObservationProvider, ProviderInterval
from backend.application.services.external_observation_store import ExternalObservationStoreService
from backend.application.services.governed_external_ingestion import AcquisitionIntent, GovernedExternalIngestionService
from backend.application.services.manual_external_refresh import ManualExternalRefreshService, ManualRefreshRequest
from backend.domains.external_context import (
    SyncAttemptResult, encode_utc_timestamp, operational_refresh_interval, resolve_series_by_key,
)
from backend.domains.patrimonial.historical_fx import FX_KEY, NORMALIZED_FLOOR, covering_acquisition, fx_storage_ready


_acquisition_lock = Lock()
_PUBLICATION_ZONE = ZoneInfo("America/Sao_Paulo")


def acquire_patrimonial_fx(
    sessions, provider: ExternalObservationProvider, start: date, end: date,
    *, utc_clock=lambda: datetime.now(timezone.utc),
) -> dict:
    """Reuse the R3 manual boundary and attest only its completely acquired interval."""
    now = utc_clock()
    if (type(start) is not date or type(end) is not date or
            not NORMALIZED_FLOOR <= start <= end <= now.astimezone(_PUBLICATION_ZONE).date() or
            (end - start).days >= 31):
        raise ValueError("SGS 1 acquisition requires an explicit interval of at most 31 civil days.")
    ttl = operational_refresh_interval(resolve_series_by_key(FX_KEY).frequency)

    # Process-local single flight. No SQLite writer is held across provider I/O.
    with _acquisition_lock:
        now = utc_clock()
        with sessions() as db:
            if not fx_storage_ready(db):
                raise RuntimeError("Patrimonial FX evidence schema has not been applied.")
            cached = covering_acquisition(db, start, end, now, known_since=now - ttl)
        if cached:
            return {"status": "CACHED", "acquisition_id": cached}

        def sync_state(key):
            with sessions() as db:
                return ExternalObservationStoreService(db, utc_clock=utc_clock).get_sync_state(key)

        request = ManualRefreshRequest(
            acquisition_id=uuid4().hex, registry_key=FX_KEY,
            intent=AcquisitionIntent.HISTORICAL_RECONCILIATION,
            historical_interval=ProviderInterval(start, end),
        )
        with sessions() as db:
            store = ExternalObservationStoreService(db, utc_clock=utc_clock)
            ingestion = GovernedExternalIngestionService(provider=provider, store=store, utc_clock=utc_clock)
            outcome = ManualExternalRefreshService(
                ingestion=ingestion, sync_state_reader=sync_state, utc_clock=utc_clock,
            ).refresh(request)

        result = outcome.ingestion
        if result is None:
            return {"status": outcome.status.value, "reason": outcome.eligibility.reason.value}
        proven_end = None
        if result.global_result in {SyncAttemptResult.SUCCESS, SyncAttemptResult.EMPTY}:
            assert not result.finalization.uncompleted_intervals
            # A completed current-day query may contain a quote, but its empty
            # part cannot prove nonpublication while this civil day is open.
            proven_end = min(end, min(
                chunk.retrieved_at.astimezone(_PUBLICATION_ZONE).date() - timedelta(days=1)
                for chunk in result.chunk_results
            ))
        with sessions.begin() as db:
            db.execute(text("""
                INSERT INTO patrimonial_fx_acquisitions
                    (acquisition_id, coverage_start, coverage_end, proven_through, outcome, known_from)
                VALUES (:id, :start, :end, :proven_end, :outcome, :known)
            """), {"id": result.acquisition_id, "start": start.isoformat(), "end": end.isoformat(),
                   "proven_end": proven_end.isoformat() if proven_end is not None and proven_end >= start else None,
                   "outcome": result.global_result.value,
                   "known": encode_utc_timestamp(utc_clock(), field="known_from")})
        return {
            "status": result.global_result.value, "acquisition_id": result.acquisition_id,
            "observations": sum(chunk.observation_count for chunk in result.chunk_results),
        }

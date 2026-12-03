"""Market V1 read model over certified R3 observations and sync state."""
from datetime import date, datetime, timedelta, timezone

from backend.application.services.external_observation_store import ExternalObservationStoreService
from backend.application.services.external_reference_context import ExternalReferenceContextService
from backend.domains.external_context import (
    EXTERNAL_SERIES_REGISTRY_VERSION, FreshnessEvidence, all_series,
    evaluate_external_series_state, resolve_series_by_key,
)


def read_market_series(db, key, *, days: int, at: datetime | None = None) -> dict:
    if days not in {30, 90, 365, 730}:
        raise ValueError("Unsupported Market period")
    definition = resolve_series_by_key(key)
    now = at or datetime.now(timezone.utc)
    end = now.date()
    start = end - timedelta(days=days - 1)
    store = ExternalObservationStoreService(db, utc_clock=lambda: now)
    events = store.list_series_history_as_of(
        provider=definition.provider, series_id=definition.series_id,
        start=start, end=end, consumer_as_of_timestamp=now,
    )
    by_date = {}
    revisions = {}
    for event in events:
        period = event.observation.content.reference_period.end.isoformat()
        by_date[period] = event
        revisions[period] = revisions.get(period, 0) + 1
    history = []
    for period, event in sorted(by_date.items()):
        content, provenance = event.observation.content, event.observation.provenance
        history.append({"observation_date": period, "value": content.value_text,
                        "unit": content.unit.value, "published_at": provenance.published_at.isoformat() if provenance.published_at else None,
                        "retrieved_at": provenance.retrieved_at.isoformat(), "known_from": event.known_from.isoformat(),
                        "revision_count": revisions[period] - 1})
    latest = store.get_latest_series_as_of(
        provider=definition.provider, series_id=definition.series_id,
        consumer_as_of_date=end, consumer_as_of_timestamp=now)
    latest_item = None
    if latest is not None:
        content, provenance = latest.observation.content, latest.observation.provenance
        latest_item = {"observation_date": content.reference_period.end.isoformat(),
                       "value": content.value_text, "unit": content.unit.value,
                       "published_at": provenance.published_at.isoformat() if provenance.published_at else None,
                       "retrieved_at": provenance.retrieved_at.isoformat(), "known_from": latest.known_from.isoformat(),
                       "revision_count": latest.knowledge_sequence - 1}
    state = store.get_sync_state(definition.registry_key)
    freshness_evidence = FreshnessEvidence.INSUFFICIENT
    if state is not None and ExternalReferenceContextService._has_current_freshness_evidence(
        event=latest, state=state, consumer_as_of_date=end,
    ):
        freshness_evidence = FreshnessEvidence.CURRENT
    evaluated = evaluate_external_series_state(
        state=state, has_eligible_observation=latest is not None,
        requested_start=start, requested_end=end,
        freshness_evidence=freshness_evidence,
        current_registry_version=EXTERNAL_SERIES_REGISTRY_VERSION,
    )
    return {"key": definition.registry_key.value, "series_id": definition.series_id,
            "concept": definition.official_concept, "frequency": definition.frequency.value,
            "unit": definition.unit.value, "currency": definition.currency,
            "source": definition.provenance.attribution, "source_url": definition.provenance.source_url,
            "license_id": definition.provenance.license_id, "period_days": days,
            "last_known": latest_item, "history": history,
            "value_status": "LAST_KNOWN" if latest_item else "UNAVAILABLE",
            "freshness": evaluated.economic_freshness.value,
            "availability": evaluated.availability.value,
            "coverage_start": state.coverage_start.isoformat() if state and state.coverage_start else None,
            "coverage_end": state.coverage_end.isoformat() if state and state.coverage_end else None,
            "sync_state": state.last_attempt_result.value if state and state.last_attempt_result else "NEVER_ACQUIRED",
            "last_success_at": state.last_success_at.isoformat() if state and state.last_success_at else None,
            "reason": evaluated.reason_code.value if evaluated.reason_code else None,
            "mode": "RECOMPUTED_R3_BITEMPORAL_HEADS", "as_of": now.isoformat()}


def market_registry() -> list[dict]:
    return [{"key": item.registry_key.value, "series_id": item.series_id,
             "concept": item.official_concept, "frequency": item.frequency.value,
             "unit": item.unit.value, "source": item.provenance.attribution}
            for item in all_series()]

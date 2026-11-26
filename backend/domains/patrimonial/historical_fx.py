"""Historical patrimonial valuation backed by the certified SGS observation journal."""
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_EVEN

from sqlalchemy import text
from sqlalchemy.orm import Session

from backend.application.services.external_observation_store import ExternalObservationStoreService
from backend.application.services.external_reference_context import (
    ExternalReferenceContextRequest, ExternalReferenceContextService,
)
from backend.domains.external_context import (
    EXTERNAL_SERIES_REGISTRY_VERSION, ExternalContextPersistenceError, RegistryKey,
    SyncAttemptResult, encode_utc_timestamp, resolve_series_by_key,
)
from backend.domains.external_context.purposes import ExternalReferencePurpose


FX_KEY = RegistryKey.BCB_SGS_USD_SELL
NORMALIZED_FLOOR = resolve_series_by_key(FX_KEY).earliest_normalized_date
MAX_RATE_AGE_DAYS = 4


def fx_storage_ready(db: Session) -> bool:
    return bool(db.execute(text("""
        SELECT 1 FROM sqlite_schema WHERE type='table' AND name='patrimonial_fx_acquisitions'
        AND EXISTS (SELECT 1 FROM pragma_table_info('patrimonial_coverage') WHERE name='fx_evidence_json')
    """)).scalar())


def covering_acquisition(
    db: Session, start: date, end: date, known_at: datetime, *, known_since: datetime | None = None,
) -> str | None:
    return db.execute(text("""
        SELECT acquisition_id FROM patrimonial_fx_acquisitions
        WHERE coverage_start <= :start AND proven_through >= :end AND known_from <= :known
          AND (:known_since IS NULL OR known_from >= :known_since)
        ORDER BY known_from DESC, acquisition_id DESC LIMIT 1
    """), {
        "start": start.isoformat(), "end": end.isoformat(),
        "known": encode_utc_timestamp(known_at, field="known_at"),
        "known_since": encode_utc_timestamp(known_since, field="known_since") if known_since is not None else None,
    }).scalar_one_or_none()


@dataclass(frozen=True)
class Quote:
    rate: Decimal
    day: date
    event_id: str
    version: int
    source_url: str
    known_from: datetime
    acquisition_id: str | None


@dataclass(frozen=True)
class Conversion:
    amount: Decimal | None
    status: str
    reason: str | None = None
    quote: Quote | None = None

    def payload(self, day: str) -> dict:
        quote = self.quote
        return {
            "amount_brl": None if self.amount is None else format(self.amount, ".2f"),
            "fx_status": self.status,
            "fx_reason": self.reason,
            "fx_source": "BCB/SGS" if quote else None,
            "fx_series": "1" if quote else None,
            "fx_date": quote.day.isoformat() if quote else None,
            "fx_rate": format(quote.rate, ".4f") if quote else None,
            "fx_age_days": (date.fromisoformat(day) - quote.day).days if quote else None,
            "fx_event_id": quote.event_id if quote else None,
            "fx_version": quote.version if quote else None,
            "fx_source_url": quote.source_url if quote else None,
            "fx_known_from": encode_utc_timestamp(quote.known_from, field="known_from") if quote else None,
            "fx_acquisition_id": quote.acquisition_id if quote else None,
        }


class HistoricalPatrimonialFX:
    def __init__(self, db: Session, *, known_at: datetime | None = None):
        self.db = db
        self.known_at = known_at if known_at is not None else datetime.now(timezone.utc)
        self._dates: dict[date, tuple[Quote | None, str | None]] = {}
        self._storage_ready: bool | None = None
        self._reference = ExternalReferenceContextService(ExternalObservationStoreService(
            db, utc_clock=lambda: self.known_at,
        ))

    @property
    def storage_ready(self) -> bool:
        if self._storage_ready is None:
            self._storage_ready = fx_storage_ready(self.db)
        return self._storage_ready

    def convert(self, native: Decimal | None, currency: str | None, day: str) -> Conversion:
        if native is None:
            return Conversion(None, "VOID")
        if currency == "BRL":
            return Conversion(native, "NATIVE_BRL")
        if currency != "USD":
            return Conversion(None, "UNAVAILABLE", "FX_UNSUPPORTED_CURRENCY")
        date_base = date.fromisoformat(day)
        if date_base not in self._dates:
            self._dates[date_base] = self._quote(date_base)
        quote, reason = self._dates[date_base]
        if quote is None:
            return Conversion(None, "UNAVAILABLE", reason)
        amount = (native * quote.rate).quantize(Decimal("0.01"), rounding=ROUND_HALF_EVEN)
        return Conversion(amount, "EXACT" if quote.day == date_base else "PREVIOUS", quote=quote)

    def _quote(self, day: date) -> tuple[Quote | None, str | None]:
        if day < NORMALIZED_FLOOR:
            return None, "FX_BEFORE_SERIES_FLOOR"
        if not self.storage_ready:
            return None, "FX_SCHEMA_PENDING"
        try:
            reference = self._reference.read_reference(ExternalReferenceContextRequest(
                purpose=ExternalReferencePurpose.PATRIMONIAL_HISTORICAL_VALUATION,
                reference_key=FX_KEY, consumer_as_of_date=day,
                consumer_as_of_timestamp=self.known_at,
            ))
        except ExternalContextPersistenceError:
            return None, "FX_SOURCE_INTEGRITY"

        event = reference.reference_replay.reference
        earliest = max(day - timedelta(days=MAX_RATE_AGE_DAYS), NORMALIZED_FLOOR)
        if event is not None:
            content = event.observation.content
            rate = Decimal(content.value_text)
            rate_day = content.reference_period.end
            if (event.registry_contract_version != EXTERNAL_SERIES_REGISTRY_VERSION or
                    rate <= 0 or rate_day > day or event.known_from > self.known_at):
                return None, "FX_SOURCE_INTEGRITY"
            acquisition = covering_acquisition(self.db, rate_day, day, self.known_at) if earliest <= rate_day < day else None
            if rate_day == day or acquisition is not None:
                return Quote(rate, rate_day, event.observation_event_id, event.knowledge_sequence,
                             event.observation.provenance.source_url, event.known_from, acquisition), None

        if covering_acquisition(self.db, earliest, day, self.known_at):
            return None, "FX_RATE_TOO_OLD" if event else "FX_NO_ELIGIBLE_RATE"
        attempt = self.db.execute(text("""
            SELECT outcome FROM patrimonial_fx_acquisitions
            WHERE :day BETWEEN coverage_start AND coverage_end AND known_from <= :known
            ORDER BY known_from DESC, acquisition_id DESC LIMIT 1
        """), {"day": day.isoformat(), "known": encode_utc_timestamp(self.known_at, field="known_at")}).scalar_one_or_none()
        if attempt:
            if attempt == SyncAttemptResult.FAILED.value:
                return None, "FX_ACQUISITION_FAILED"
            if attempt == SyncAttemptResult.PARTIAL.value:
                return None, "FX_ACQUISITION_PARTIAL"
        return None, "FX_COVERAGE_INCOMPLETE"

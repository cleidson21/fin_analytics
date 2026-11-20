"""Map the governed monthly SGS 433 observation to Planning's read surface."""

from datetime import date, datetime, timezone

from sqlalchemy.orm import Session

from backend.application.dtos.planning_dto import PlanningIpcaObservationDTO, PlanningIpcaReferenceDTO
from backend.application.services.external_observation_store import ExternalObservationStoreService
from backend.application.services.external_reference_context import (
    ExternalReferenceContextRequest,
    ExternalReferenceContextService,
)
from backend.domains.external_context import (
    EXTERNAL_SERIES_REGISTRY_VERSION,
    EconomicFreshness,
    RegistryKey,
    resolve_series_by_key,
)
from backend.domains.external_context.purposes import ExternalReferencePurpose


def planning_ipca_now() -> datetime:
    return datetime.now().astimezone()


def read_planning_ipca_reference(
    db: Session, as_of_date: date, local_now: datetime,
) -> PlanningIpcaReferenceDTO:
    consulted_at = local_now.astimezone(timezone.utc)
    context = {"as_of_date": as_of_date, "consulted_at": consulted_at}
    if as_of_date != local_now.date():
        return PlanningIpcaReferenceDTO(status="DATE_OUT_OF_SCOPE", **context)

    key = RegistryKey.BCB_SGS_IPCA_MONTHLY
    store = ExternalObservationStoreService(db, utc_clock=lambda: consulted_at)
    result = ExternalReferenceContextService(store).read_reference(
        ExternalReferenceContextRequest(
            purpose=ExternalReferencePurpose.PLANNING_IPCA_MONTHLY_REFERENCE,
            reference_key=key,
            consumer_as_of_date=as_of_date,
            consumer_as_of_timestamp=consulted_at,
        )
    )
    event = result.reference_replay.reference
    if event is None:
        return PlanningIpcaReferenceDTO(status="NO_OBSERVATION", **context)

    observation = event.observation
    content = observation.content
    provenance = observation.provenance
    definition = resolve_series_by_key(key)
    if (
        observation.registry_key is not key
        or event.registry_contract_version != EXTERNAL_SERIES_REGISTRY_VERSION
        or content.provider is not definition.provider
        or content.series_id != definition.series_id
        or content.unit is not definition.unit
        or content.frequency is not definition.frequency
        or content.currency != definition.currency
        or content.scope is not definition.scope
        or content.semantic_class is not definition.semantic_class
        or content.value_scale != definition.normalization_scale
        or not content.value.is_finite()
        or provenance.source_url != definition.provenance.source_url
        or provenance.license_id != definition.provenance.license_id
    ):
        return PlanningIpcaReferenceDTO(status="INVALID_OBSERVATION", **context)

    if content.reference_period.end > as_of_date or event.known_from > consulted_at:
        return PlanningIpcaReferenceDTO(status="TEMPORALLY_INCOMPATIBLE", **context)

    operational = result.operational_state_snapshot
    freshness = operational.economic_freshness
    state = operational.sync_state
    if freshness is EconomicFreshness.CURRENT and (
        state is None or state.last_success_at is None or state.last_success_at > consulted_at
    ):
        freshness = EconomicFreshness.UNKNOWN

    return PlanningIpcaReferenceDTO(
        status="AVAILABLE" if freshness is EconomicFreshness.CURRENT else "UNCONFIRMED_FRESHNESS",
        freshness=freshness.value,
        observation=PlanningIpcaObservationDTO(
            provider=content.provider.value,
            series_id=content.series_id,
            unit=content.unit.value,
            source_name=definition.provenance.source_name,
            value=content.value_text,
            reference_period_end=content.reference_period.end,
            known_from=event.known_from,
            source_url=provenance.source_url,
            license_id=provenance.license_id,
        ),
        **context,
    )

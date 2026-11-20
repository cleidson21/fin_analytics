"""Map the authorized, point-in-time SGS 432 read to the Planning surface."""

from datetime import date, datetime, timezone
from decimal import Decimal

from sqlalchemy.orm import Session

from backend.application.dtos.planning_dto import (
    PlanningSelicObservationDTO,
    PlanningSelicReferenceDTO,
)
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


def planning_selic_now() -> datetime:
    return datetime.now().astimezone()


def read_planning_selic_reference(
    db: Session, as_of_date: date, local_now: datetime,
) -> PlanningSelicReferenceDTO:
    consulted_at = local_now.astimezone(timezone.utc)
    response_context = {"as_of_date": as_of_date, "consulted_at": consulted_at}
    if as_of_date != local_now.date():
        return PlanningSelicReferenceDTO(status="DATE_OUT_OF_SCOPE", **response_context)

    key = RegistryKey.BCB_SGS_SELIC_TARGET
    store = ExternalObservationStoreService(db, utc_clock=lambda: consulted_at)
    result = ExternalReferenceContextService(store).read_reference(
        ExternalReferenceContextRequest(
            purpose=ExternalReferencePurpose.PLANNING_SELIC_TARGET_REFERENCE,
            reference_key=key,
            consumer_as_of_date=as_of_date,
            consumer_as_of_timestamp=consulted_at,
        )
    )
    event = result.reference_replay.reference
    if event is None:
        return PlanningSelicReferenceDTO(status="NO_OBSERVATION", **response_context)

    observation = event.observation
    content = observation.content
    definition = resolve_series_by_key(key)
    if (
        observation.registry_key is not key
        or event.registry_contract_version != EXTERNAL_SERIES_REGISTRY_VERSION
        or content.unit is not definition.unit
        or content.frequency is not definition.frequency
        or content.currency != definition.currency
        or content.scope is not definition.scope
        or content.semantic_class is not definition.semantic_class
        or content.value_scale != definition.normalization_scale
        or not content.value.is_finite()
        or content.value <= Decimal("-100")
    ):
        return PlanningSelicReferenceDTO(status="INVALID_OBSERVATION", **response_context)

    if content.reference_period.end > as_of_date or event.known_from > consulted_at:
        return PlanningSelicReferenceDTO(status="TEMPORALLY_INCOMPATIBLE", **response_context)

    operational = result.operational_state_snapshot
    freshness = operational.economic_freshness
    state = operational.sync_state
    if freshness is EconomicFreshness.CURRENT and (
        state is None or state.last_success_at is None
        or state.last_success_at > consulted_at
    ):
        freshness = EconomicFreshness.UNKNOWN

    return PlanningSelicReferenceDTO(
        status="AVAILABLE" if freshness is EconomicFreshness.CURRENT else "UNCONFIRMED_FRESHNESS",
        freshness=freshness.value,
        observation=PlanningSelicObservationDTO(
            provider=content.provider.value,
            series_id=content.series_id,
            unit=content.unit.value,
            value=content.value_text,
            observation_date=content.reference_period.end,
            known_from=event.known_from,
            source_url=observation.provenance.source_url,
            license_id=observation.provenance.license_id,
        ),
        **response_context,
    )

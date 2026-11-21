from uuid import UUID

import sqlalchemy as sa
from sqlalchemy.dialects.sqlite import insert
from sqlalchemy.orm import Session

from backend.infrastructure.persistence.saved_scenario_tables import creation_receipts as receipts
from backend.infrastructure.persistence.saved_scenario_tables import saved_scenarios as scenarios

SUMMARY = (scenarios.c.id, scenarios.c.name, scenarios.c.revision, scenarios.c.contract_version,
           scenarios.c.created_at, scenarios.c.updated_at)


class SavedScenarioRepository:
    def __init__(self, session: Session, owner: UUID):
        self.session = session
        self.owner = owner

    def owned(self, scenario_id: UUID):
        return (scenarios.c.owner_id == self.owner, scenarios.c.id == scenario_id)

    def list(self):
        return self.session.execute(
            sa.select(*SUMMARY).where(scenarios.c.owner_id == self.owner)
            .order_by(scenarios.c.updated_at.desc(), scenarios.c.id)
        ).mappings().all()

    def get(self, scenario_id: UUID):
        return self.session.execute(sa.select(scenarios).where(*self.owned(scenario_id))).mappings().one_or_none()

    def reserve_creation(self, request_key, scenario_id, fingerprint, now, expires):
        # Make the first statement a write so competing SQLite writers serialize before reading.
        self.session.execute(sa.delete(receipts).where(receipts.c.expires_at <= now))
        reserved = self.session.execute(
            insert(receipts).values(owner_id=self.owner, request_key=request_key, scenario_id=scenario_id,
                                    fingerprint=fingerprint, created_at=now, expires_at=expires)
            .on_conflict_do_nothing(index_elements=[receipts.c.owner_id, receipts.c.request_key])
        ).rowcount == 1
        receipt = self.session.execute(sa.select(receipts).where(
            receipts.c.owner_id == self.owner, receipts.c.request_key == request_key,
        )).mappings().one()
        return reserved, receipt

    def insert(self, scenario_id, name, projection, now):
        self.session.execute(sa.insert(scenarios).values(
            id=scenario_id, owner_id=self.owner, name=name, projection=projection, revision=1,
            contract_version=1, created_at=now, updated_at=now,
        ))

    def replace(self, scenario_id, revision, name, projection, now):
        return self.session.execute(
            sa.update(scenarios).where(*self.owned(scenario_id), scenarios.c.revision == revision,
                                       scenarios.c.contract_version == 1)
            .values(name=name, projection=projection, revision=scenarios.c.revision + 1, updated_at=now)
            .returning(scenarios)
        ).mappings().one_or_none()

    def delete(self, scenario_id, revision):
        return self.session.execute(sa.delete(scenarios).where(
            *self.owned(scenario_id), scenarios.c.revision == revision,
        )).rowcount == 1

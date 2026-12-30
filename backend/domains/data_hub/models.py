"""SQLAlchemy persistence models for the Data Hub governed staging, links, decisions and observed facts.

DDL is owned by the linear Alembic revision `f2c8d4a1b905` (successor of `e4b6a2c9d713`); these
mappings must stay column-compatible with it. Foreign keys to the Pierre composite `accounts`
table are declared in the migration only (that table belongs to a different declarative base).

Design constraints (Data Hub 01.3):
- Canonical accounts are the Pierre composite identity `(provider, external_id)`; no `accounts.id`.
- Admitted facts live in `data_hub_observed_entries`, NEVER in the certified Pierre `transactions`.
- `owner_id` is the 32-char lowercase hex of `users.id` (same storage as `users` and briefing runs).
- Staging rows, decision events and observed entries are append-only (enforced by SQLite triggers).
"""
from __future__ import annotations

from sqlalchemy import (
    Boolean,
    Column,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    text,
)

from backend.database.base import Base


class DataHubAccountLinkModel(Base):
    __tablename__ = "data_hub_account_links"
    __table_args__ = (
        Index(
            "ux_dh_account_links_active_external",
            "owner_id",
            "source_namespace",
            "institution_code",
            "external_account_id",
            unique=True,
            sqlite_where=text("state = 'ACTIVE'"),
        ),
        Index("ix_dh_account_links_owner_state", "owner_id", "state"),
        {"keep_existing": True},
    )

    id = Column(String(36), primary_key=True)
    owner_id = Column(String(32), ForeignKey("users.id"), nullable=False, index=True)
    installation_id = Column(String(64), nullable=False)
    canonical_ref_kind = Column(String(24), nullable=False, default="PIERRE_ACCOUNT")
    canonical_provider = Column(String, nullable=False)
    canonical_external_id = Column(String, nullable=False)
    source_namespace = Column(String(24), nullable=False)
    institution_code = Column(String(96), nullable=False)
    external_account_id = Column(String(96), nullable=False)
    currency_code = Column(String(3), nullable=False)
    capabilities_json = Column(Text, nullable=False)
    ownership_evidence_kind = Column(String(48), nullable=False)
    ownership_evidence_note = Column(String(240), nullable=True)
    revision = Column(Integer, nullable=False, default=1)
    valid_until = Column(String(40), nullable=False)
    state = Column(String(16), nullable=False, default="ACTIVE")
    revoked_at = Column(String(40), nullable=True)
    revocation_reason = Column(String(240), nullable=True)
    created_at = Column(String(40), nullable=False)
    updated_at = Column(String(40), nullable=False)


class DataHubStagingRunModel(Base):
    __tablename__ = "data_hub_staging_runs"
    __table_args__ = (
        Index(
            "ux_dh_staging_runs_owner_idempotency",
            "owner_id",
            "confirmation_idempotency_key",
            unique=True,
            sqlite_where=text("confirmation_idempotency_key IS NOT NULL"),
        ),
        Index("ix_dh_staging_runs_owner_created", "owner_id", "created_at"),
        {"keep_existing": True},
    )

    id = Column(String(36), primary_key=True)
    owner_id = Column(String(32), ForeignKey("users.id"), nullable=False, index=True)
    account_link_id = Column(String(36), ForeignKey("data_hub_account_links.id"), nullable=True)
    account_link_revision = Column(Integer, nullable=True)
    canonical_provider = Column(String, nullable=True)
    canonical_external_id = Column(String, nullable=True)
    file_format = Column(String(24), nullable=False)
    source_namespace = Column(String(24), nullable=False)
    parser_id = Column(String(64), nullable=False)
    parser_version = Column(String(96), nullable=False)
    layout_id = Column(String(96), nullable=True)
    encoding_used = Column(String(24), nullable=False)
    document_sha256 = Column(String(64), nullable=False)
    byte_size = Column(Integer, nullable=False)
    institution_code = Column(String(96), nullable=False)
    external_account_id = Column(String(96), nullable=False)
    declared_currency = Column(String(3), nullable=False)
    scope_json = Column(Text, nullable=False)
    authorization_snapshot_json = Column(Text, nullable=False)
    coverage_notes_json = Column(Text, nullable=False)
    invalid_rows_json = Column(Text, nullable=False)
    total_rows_seen = Column(Integer, nullable=False)
    valid_rows_parsed = Column(Integer, nullable=False)
    invalid_rows_count = Column(Integer, nullable=False)
    formula_warnings_count = Column(Integer, nullable=False)
    state = Column(String(24), nullable=False, default="STAGED")
    revision = Column(Integer, nullable=False, default=1)
    confirmed_at = Column(String(40), nullable=True)
    confirmed_preview_digest = Column(String(64), nullable=True)
    confirmation_idempotency_key = Column(String(128), nullable=True)
    confirmation_result_json = Column(Text, nullable=True)
    created_at = Column(String(40), nullable=False)
    updated_at = Column(String(40), nullable=False)


class DataHubStagedEntryModel(Base):
    __tablename__ = "data_hub_staged_entries"
    __table_args__ = (
        UniqueConstraint("run_id", "row_number", name="uq_dh_staged_entry_run_row"),
        UniqueConstraint("run_id", "row_fingerprint", name="uq_dh_staged_entry_run_fp"),
        {"keep_existing": True},
    )

    id = Column(String(36), primary_key=True)
    run_id = Column(String(36), ForeignKey("data_hub_staging_runs.id"), nullable=False, index=True)
    row_number = Column(Integer, nullable=False)
    row_fingerprint = Column(String(64), nullable=False)
    source_namespace = Column(String(24), nullable=False)
    institution_code = Column(String(96), nullable=False)
    external_account_id = Column(String(96), nullable=False)
    external_account_type = Column(String(32), nullable=True)
    fitid = Column(String(255), nullable=True)
    effective_date = Column(String(10), nullable=False)
    competence_month = Column(String(7), nullable=False)
    currency = Column(String(3), nullable=False)
    entry_type = Column(String(32), nullable=False)
    amount_decimal_text = Column(String(48), nullable=False)
    description = Column(String(240), nullable=False)
    formula_injection_flagged = Column(Boolean, nullable=False, default=False)
    provenance_json = Column(Text, nullable=False)


class DataHubDecisionEventModel(Base):
    __tablename__ = "data_hub_decision_events"
    __table_args__ = (
        Index("ix_dh_decision_events_run_fp", "run_id", "row_fingerprint"),
        {"keep_existing": True},
    )

    id = Column(String(36), primary_key=True)
    run_id = Column(String(36), ForeignKey("data_hub_staging_runs.id"), nullable=False, index=True)
    owner_id = Column(String(32), nullable=False)
    run_revision = Column(Integer, nullable=False)
    preview_digest = Column(String(64), nullable=False)
    row_fingerprint = Column(String(64), nullable=False)
    row_number = Column(Integer, nullable=False)
    effect_at_decision = Column(String(32), nullable=False)
    action = Column(String(24), nullable=False)
    reason = Column(String(240), nullable=False)
    actor_id = Column(String(32), nullable=False)
    decided_at = Column(String(40), nullable=False)


class DataHubObservedEntryModel(Base):
    """Admitted external fact with individual provenance.

    It is evidence admitted by the holder from a governed document. It is neither a Pierre
    transaction nor an input of the budget, balance or dashboard engines.
    """

    __tablename__ = "data_hub_observed_entries"
    __table_args__ = (
        Index(
            "ux_dh_observed_composite_fitid",
            "owner_id",
            "source_namespace",
            "institution_code",
            "external_account_id",
            "fitid",
            unique=True,
            sqlite_where=text("fitid IS NOT NULL"),
        ),
        UniqueConstraint("run_id", "row_fingerprint", name="uq_dh_observed_run_fp"),
        Index("ix_dh_observed_owner_account_date", "owner_id", "canonical_provider",
              "canonical_external_id", "effective_date"),
        {"keep_existing": True},
    )

    id = Column(String(36), primary_key=True)
    owner_id = Column(String(32), ForeignKey("users.id"), nullable=False)
    run_id = Column(String(36), ForeignKey("data_hub_staging_runs.id"), nullable=False)
    staged_entry_id = Column(String(36), ForeignKey("data_hub_staged_entries.id"), nullable=False)
    account_link_id = Column(String(36), ForeignKey("data_hub_account_links.id"), nullable=False)
    canonical_ref_kind = Column(String(24), nullable=False, default="PIERRE_ACCOUNT")
    canonical_provider = Column(String, nullable=False)
    canonical_external_id = Column(String, nullable=False)
    source_namespace = Column(String(24), nullable=False)
    institution_code = Column(String(96), nullable=False)
    external_account_id = Column(String(96), nullable=False)
    fitid = Column(String(255), nullable=True)
    row_fingerprint = Column(String(64), nullable=False)
    entry_type = Column(String(32), nullable=False)
    amount_decimal_text = Column(String(48), nullable=False)
    currency = Column(String(3), nullable=False)
    effective_date = Column(String(10), nullable=False)
    competence_month = Column(String(7), nullable=False)
    description = Column(String(240), nullable=False)
    matched_reference = Column(String(160), nullable=True)
    decision_id = Column(String(36), nullable=True)
    document_sha256 = Column(String(64), nullable=False)
    parser_id = Column(String(64), nullable=False)
    parser_version = Column(String(96), nullable=False)
    preview_digest = Column(String(64), nullable=False)
    idempotency_key = Column(String(128), nullable=False)
    admitted_at = Column(String(40), nullable=False)

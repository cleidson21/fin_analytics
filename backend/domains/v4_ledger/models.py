"""Single canonical SQLAlchemy ORM models for the FinAnalytics V4 financial core (V4-01.2 + V4-02A).

Design invariants:
- Uses `backend.database.base.Base` exclusively (NO third declarative base).
- Explicitly imports `UserModel` so fresh-process bootstrap (`init_v4_database`) never fails with
  `NoReferencedTableError` regardless of import order.
- Every owner-scoped entity carries `owner_id` (32-char lowercase hex matching `users.id`)
  AND relational integrity is enforced at the database level via composite `(owner_id, id)`
  foreign keys AND SQLite INSERT/UPDATE triggers covering all taxonomy relations.
- Exact `Decimal` amounts stored as text (`*_decimal`).
- Clean separation of:
  1. `v4_observations` (append-only RAW snapshots, scoped by `(owner_id, connection_id, source_namespace, idempotency_hash)`),
  2. `v4_account_balances` (observed balances with explicit type, currency, timestamp, provenance, freshness),
  3. `v4_transactions` (stable canonical identity with temporal/version evidence, separate `purchase_date` and `official_due_date`),
  4. `v4_transaction_revisions` (append-only diff log of source updates),
  5. `v4_transaction_classifications` + `v4_classification_events` (holder decisions & audit),
  6. `v4_sync_runs` + `v4_sync_cursors` (atomic paginated sync & idempotent resumption).
"""
from __future__ import annotations

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Column,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    text,
)

from backend.database.base import Base
from backend.infrastructure.persistence.models.user import UserModel  # noqa: F401  # Registers `users` in Base.metadata


class V4SchemaMetaModel(Base):
    """Explicit V4 baseline marker (checked alongside strict allowlist, FKs, indexes, triggers & Alembic head)."""

    __tablename__ = "v4_schema_meta"
    __table_args__ = ({"keep_existing": True},)

    key = Column(String(64), primary_key=True)
    value = Column(String(255), nullable=False)
    updated_at = Column(String(40), nullable=False)


class V4OwnerAuthorizationModel(Base):
    """Explicit owner-scoped authorization record; fixtures NEVER create or reactivate revoked rows."""

    __tablename__ = "v4_owner_authorizations"
    __table_args__ = (
        CheckConstraint("state IN ('ACTIVE', 'REVOKED', 'EXPIRED')", name="ck_v4_owner_auth_state"),
        Index("ix_v4_owner_auth_owner_state", "owner_id", "state"),
        {"keep_existing": True},
    )

    id = Column(String(36), primary_key=True)
    owner_id = Column(String(32), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    scope_kind = Column(String(48), nullable=False)
    capabilities_json = Column(Text, nullable=False)
    state = Column(String(16), nullable=False, default="ACTIVE")
    valid_until = Column(String(40), nullable=True)
    revoked_at = Column(String(40), nullable=True)
    created_at = Column(String(40), nullable=False)


class V4ConnectionModel(Base):
    """Provider connection & consent lifecycle (strictly separate from app owner authorization)."""

    __tablename__ = "v4_connections"
    __table_args__ = (
        CheckConstraint(
            "consent_state IN ('ACTIVE', 'EXPIRED', 'REVOKED', 'LOGIN_ERROR', 'UNVERIFIED', 'STATIC_FILE')",
            name="ck_v4_connection_consent_state",
        ),
        CheckConstraint(
            "transport_mode IN ('SIMULATED', 'LIVE_READ', 'FILE', 'HISTORICAL', 'LIVE_DISABLED')",
            name="ck_v4_connection_transport_mode",
        ),
        UniqueConstraint("owner_id", "id", name="uq_v4_connections_owner_id"),
        UniqueConstraint("owner_id", "provider", "external_item_id", name="uq_v4_conn_owner_provider_item"),
        Index("ix_v4_connections_owner_provider", "owner_id", "provider"),
        {"keep_existing": True},
    )

    id = Column(String(36), primary_key=True)
    owner_id = Column(String(32), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    provider = Column(String(32), nullable=False)
    external_item_id = Column(String(128), nullable=False)
    institution_name = Column(String(120), nullable=False)
    institution_code = Column(String(32), nullable=True)
    connector_kind = Column(String(48), nullable=False, default="OPEN_FINANCE")
    transport_mode = Column(String(24), nullable=False, default="SIMULATED")
    authorized_resources_json = Column(
        Text,
        nullable=False,
        default='["ACCOUNTS","BALANCES","TRANSACTIONS","BILLS","INVESTMENTS"]',
    )
    consent_state = Column(String(24), nullable=False, default="ACTIVE")
    consent_granted_at = Column(String(40), nullable=True)
    consent_expires_at = Column(String(40), nullable=True)
    consent_revoked_at = Column(String(40), nullable=True)
    last_synced_at = Column(String(40), nullable=True)
    created_at = Column(String(40), nullable=False)
    updated_at = Column(String(40), nullable=False)


class V4AccountModel(Base):
    """Provider-agnostic canonical financial account owned by a specific holder."""

    __tablename__ = "v4_accounts"
    __table_args__ = (
        CheckConstraint(
            "account_type IN ('CHECKING', 'SAVINGS', 'CREDIT_CARD', 'INVESTMENT', 'CASH')",
            name="ck_v4_account_type",
        ),
        CheckConstraint("length(currency_code) = 3", name="ck_v4_account_currency_iso"),
        UniqueConstraint("owner_id", "id", name="uq_v4_accounts_owner_id"),
        Index("ix_v4_accounts_owner_active", "owner_id", "is_active"),
        {"keep_existing": True},
    )

    id = Column(String(36), primary_key=True)
    owner_id = Column(String(32), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    name = Column(String(120), nullable=False)
    account_type = Column(String(24), nullable=False)
    currency_code = Column(String(3), nullable=False)
    institution_name = Column(String(120), nullable=False)
    is_active = Column(Boolean, nullable=False, default=True)
    created_at = Column(String(40), nullable=False)
    updated_at = Column(String(40), nullable=False)


class V4AccountExternalLinkModel(Base):
    """Revocable link between a canonical account and an external account (same owner enforced by DB FK)."""

    __tablename__ = "v4_account_external_links"
    __table_args__ = (
        CheckConstraint("link_state IN ('ACTIVE', 'REVOKED', 'SUPERSEDED')", name="ck_v4_link_state"),
        ForeignKeyConstraint(
            ["owner_id", "account_id"], ["v4_accounts.owner_id", "v4_accounts.id"],
            ondelete="RESTRICT", name="fk_v4_links_owner_account",
        ),
        ForeignKeyConstraint(
            ["owner_id", "connection_id"], ["v4_connections.owner_id", "v4_connections.id"],
            ondelete="RESTRICT", name="fk_v4_links_owner_connection",
        ),
        Index(
            "ux_v4_active_external_account",
            "owner_id",
            "source_namespace",
            "connection_id",
            "external_account_id",
            unique=True,
            sqlite_where=text("link_state = 'ACTIVE'"),
        ),
        Index("ix_v4_links_owner_account", "owner_id", "account_id"),
        {"keep_existing": True},
    )

    id = Column(String(36), primary_key=True)
    owner_id = Column(String(32), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    account_id = Column(String(36), nullable=False)
    connection_id = Column(String(36), nullable=False)
    source_namespace = Column(String(32), nullable=False)
    external_account_id = Column(String(128), nullable=False)
    external_account_number_masked = Column(String(64), nullable=True)
    currency_code = Column(String(3), nullable=False)
    link_state = Column(String(16), nullable=False, default="ACTIVE")
    linked_at = Column(String(40), nullable=False)
    revoked_at = Column(String(40), nullable=True)


class V4ObservationModel(Base):
    """Append-only RAW provider observation envelope scoped by owner AND connection_id."""

    __tablename__ = "v4_observations"
    __table_args__ = (
        CheckConstraint(
            "resource_kind IN ('TRANSACTION', 'BALANCE', 'INVESTMENT_POSITION', 'INVESTMENT_EVENT', 'BILL')",
            name="ck_v4_obs_resource_kind",
        ),
        UniqueConstraint("owner_id", "id", name="uq_v4_observations_owner_id"),
        UniqueConstraint(
            "owner_id",
            "connection_id",
            "source_namespace",
            "idempotency_hash",
            name="uq_v4_obs_idempotency",
        ),
        ForeignKeyConstraint(
            ["owner_id", "connection_id"], ["v4_connections.owner_id", "v4_connections.id"],
            ondelete="RESTRICT", name="fk_v4_obs_owner_connection",
        ),
        ForeignKeyConstraint(
            ["owner_id", "account_id"], ["v4_accounts.owner_id", "v4_accounts.id"],
            ondelete="RESTRICT", name="fk_v4_obs_owner_account",
        ),
        ForeignKeyConstraint(
            ["owner_id", "supersedes_observation_id"], ["v4_observations.owner_id", "v4_observations.id"],
            ondelete="RESTRICT", name="fk_v4_obs_owner_supersedes",
        ),
        Index("ix_v4_obs_owner_account_kind", "owner_id", "account_id", "resource_kind"),
        {"keep_existing": True},
    )

    id = Column(String(36), primary_key=True)
    owner_id = Column(String(32), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    connection_id = Column(String(36), nullable=False)
    account_id = Column(String(36), nullable=False)
    source_namespace = Column(String(32), nullable=False)
    resource_kind = Column(String(32), nullable=False)
    external_record_id = Column(String(255), nullable=True)
    provider_id = Column(String(255), nullable=True)
    idempotency_hash = Column(String(64), nullable=False)
    raw_payload_json = Column(Text, nullable=False)
    observed_at = Column(String(40), nullable=False)
    retrieved_at = Column(String(40), nullable=False)
    freshness_state = Column(String(24), nullable=False, default="FRESH")
    supersedes_observation_id = Column(String(36), nullable=True)


class V4AccountBalanceModel(Base):
    """Observed account/card balance snapshot — distinguishes bank, card, credit limit, and investments."""

    __tablename__ = "v4_account_balances"
    __table_args__ = (
        CheckConstraint(
            "balance_type IN ('BANK_CURRENT', 'BANK_AVAILABLE', 'CREDIT_CARD_CURRENT', 'CREDIT_LIMIT', 'AVAILABLE_CREDIT_LIMIT', 'INVESTMENT_TOTAL')",
            name="ck_v4_bal_type",
        ),
        CheckConstraint("length(currency_code) = 3", name="ck_v4_bal_currency_iso"),
        CheckConstraint(
            "availability_state IN ('AVAILABLE', 'UNAVAILABLE_IN_SOURCE', 'STALE')",
            name="ck_v4_bal_avail",
        ),
        CheckConstraint("freshness_state IN ('FRESH', 'STALE', 'UNKNOWN')", name="ck_v4_bal_freshness"),
        UniqueConstraint("observation_id", name="uq_v4_bal_observation"),
        ForeignKeyConstraint(
            ["owner_id", "connection_id"], ["v4_connections.owner_id", "v4_connections.id"],
            ondelete="RESTRICT", name="fk_v4_bal_owner_connection",
        ),
        ForeignKeyConstraint(
            ["owner_id", "account_id"], ["v4_accounts.owner_id", "v4_accounts.id"],
            ondelete="RESTRICT", name="fk_v4_bal_owner_account",
        ),
        ForeignKeyConstraint(
            ["owner_id", "observation_id"], ["v4_observations.owner_id", "v4_observations.id"],
            ondelete="RESTRICT", name="fk_v4_bal_owner_obs",
        ),
        Index("ix_v4_bal_owner_acct_type", "owner_id", "account_id", "balance_type", "reference_at"),
        {"keep_existing": True},
    )

    id = Column(String(36), primary_key=True)
    owner_id = Column(String(32), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    connection_id = Column(String(36), nullable=False)
    account_id = Column(String(36), nullable=False)
    observation_id = Column(String(36), nullable=False)
    source_namespace = Column(String(32), nullable=False)
    balance_type = Column(String(32), nullable=False)
    amount_decimal = Column(String(48), nullable=True)  # NULL when unavailable — NEVER coerced to 0!
    currency_code = Column(String(3), nullable=False)
    reference_at = Column(String(40), nullable=False)
    availability_state = Column(String(24), nullable=False, default="AVAILABLE")
    freshness_state = Column(String(16), nullable=False, default="FRESH")
    observed_at = Column(String(40), nullable=False)


class V4TransactionModel(Base):
    """Stable canonical transaction updated only when source temporal/version evidence justifies it."""

    __tablename__ = "v4_transactions"
    __table_args__ = (
        CheckConstraint("direction IN ('DEBIT', 'CREDIT')", name="ck_v4_tx_direction"),
        CheckConstraint("status IN ('POSTED', 'PENDING', 'CANCELLED', 'UNKNOWN')", name="ck_v4_tx_status"),
        CheckConstraint(
            "status_interpretation IN ('CONFIRMED_POSTED', 'OBSERVED_FUTURE_INSTALLMENT', 'PENDING_IN_FLIGHT', 'PENDING_UNVERIFIED_HISTORY', 'CANCELLED_BY_SOURCE', 'EXTERNAL_STATUS_UNKNOWN')",
            name="ck_v4_tx_status_interp",
        ),
        CheckConstraint("length(currency_code) = 3", name="ck_v4_tx_currency_iso"),
        CheckConstraint(
            "reconciliation_flag IN ('NONE', 'PROBABLE_DUPLICATE', 'RECONNECTION_CANDIDATE', 'TRANSFER_CANDIDATE', 'CARD_PAYMENT_CANDIDATE', 'ORDER_CONFLICT')",
            name="ck_v4_tx_rec_flag",
        ),
        UniqueConstraint("owner_id", "id", name="uq_v4_transactions_owner_id"),
        ForeignKeyConstraint(
            ["owner_id", "account_id"], ["v4_accounts.owner_id", "v4_accounts.id"],
            ondelete="RESTRICT", name="fk_v4_tx_owner_account",
        ),
        ForeignKeyConstraint(
            ["owner_id", "connection_id"], ["v4_connections.owner_id", "v4_connections.id"],
            ondelete="RESTRICT", name="fk_v4_tx_owner_connection",
        ),
        ForeignKeyConstraint(
            ["owner_id", "latest_observation_id"], ["v4_observations.owner_id", "v4_observations.id"],
            ondelete="RESTRICT", name="fk_v4_tx_owner_latest_obs",
        ),
        ForeignKeyConstraint(
            ["owner_id", "reconciliation_peer_id"], ["v4_transactions.owner_id", "v4_transactions.id"],
            ondelete="RESTRICT", name="fk_v4_tx_owner_rec_peer",
        ),
        Index(
            "ux_v4_tx_canonical_source_identity",
            "owner_id",
            "connection_id",
            "account_id",
            "source_namespace",
            "external_record_id",
            unique=True,
            sqlite_where=text("external_record_id IS NOT NULL"),
        ),
        Index("ix_v4_tx_owner_date", "owner_id", "occurred_on"),
        Index("ix_v4_tx_owner_account_month", "owner_id", "account_id", "competence_month"),
        {"keep_existing": True},
    )

    id = Column(String(36), primary_key=True)
    owner_id = Column(String(32), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    account_id = Column(String(36), nullable=False)
    connection_id = Column(String(36), nullable=False)
    latest_observation_id = Column(String(36), nullable=False)
    source_namespace = Column(String(32), nullable=False)
    external_record_id = Column(String(255), nullable=True)
    provider_id = Column(String(255), nullable=True)
    occurred_on = Column(String(10), nullable=False)
    purchase_date = Column(String(10), nullable=True)
    posted_on = Column(String(10), nullable=True)
    official_due_date = Column(String(10), nullable=True)
    competence_month = Column(String(7), nullable=False)
    amount_decimal = Column(String(48), nullable=False)
    currency_code = Column(String(3), nullable=False)
    direction = Column(String(10), nullable=False)
    status = Column(String(16), nullable=False)
    raw_status = Column(String(64), nullable=False)
    status_interpretation = Column(String(32), nullable=False)
    raw_description = Column(String(240), nullable=False)
    merchant_name = Column(String(160), nullable=True)
    raw_provider_category_id = Column(String(96), nullable=True)
    raw_provider_category_name = Column(String(120), nullable=True)
    installment_number = Column(Integer, nullable=True)
    total_installments = Column(Integer, nullable=True)
    bill_external_id = Column(String(128), nullable=True)
    reconciliation_flag = Column(String(32), nullable=False, default="NONE")
    reconciliation_peer_id = Column(String(36), nullable=True)
    source_updated_at = Column(String(40), nullable=True)
    source_version = Column(Integer, nullable=True)
    last_retrieved_at = Column(String(40), nullable=False)
    last_as_of_date = Column(String(10), nullable=True)
    revision = Column(Integer, nullable=False, default=1)
    created_at = Column(String(40), nullable=False)
    updated_at = Column(String(40), nullable=False)


class V4TransactionRevisionModel(Base):
    """Append-only history of source-driven updates to a canonical transaction."""

    __tablename__ = "v4_transaction_revisions"
    __table_args__ = (
        ForeignKeyConstraint(
            ["owner_id", "transaction_id"], ["v4_transactions.owner_id", "v4_transactions.id"],
            ondelete="RESTRICT", name="fk_v4_tx_rev_owner_tx",
        ),
        ForeignKeyConstraint(
            ["owner_id", "observation_id"], ["v4_observations.owner_id", "v4_observations.id"],
            ondelete="RESTRICT", name="fk_v4_tx_rev_owner_obs",
        ),
        UniqueConstraint("transaction_id", "revision_number", name="uq_v4_tx_rev_tx_num"),
        Index("ix_v4_tx_rev_owner_tx", "owner_id", "transaction_id"),
        {"keep_existing": True},
    )

    id = Column(String(36), primary_key=True)
    transaction_id = Column(String(36), nullable=False)
    owner_id = Column(String(32), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    revision_number = Column(Integer, nullable=False)
    observation_id = Column(String(36), nullable=False)
    changed_fields_json = Column(Text, nullable=False)
    before_json = Column(Text, nullable=False)
    after_json = Column(Text, nullable=False)
    recorded_at = Column(String(40), nullable=False)


class V4InvestmentObservationModel(Base):
    """Observed investment position preserving missing cost basis explicitly."""

    __tablename__ = "v4_investment_observations"
    __table_args__ = (
        CheckConstraint(
            "cost_basis_status IN ('AVAILABLE', 'UNAVAILABLE_IN_SOURCE')",
            name="ck_v4_inv_cost_basis_status",
        ),
        UniqueConstraint("observation_id", name="uq_v4_inv_observation"),
        ForeignKeyConstraint(
            ["owner_id", "account_id"], ["v4_accounts.owner_id", "v4_accounts.id"],
            ondelete="RESTRICT", name="fk_v4_inv_owner_account",
        ),
        ForeignKeyConstraint(
            ["owner_id", "observation_id"], ["v4_observations.owner_id", "v4_observations.id"],
            ondelete="RESTRICT", name="fk_v4_inv_owner_obs",
        ),
        Index("ix_v4_inv_owner_account", "owner_id", "account_id"),
        {"keep_existing": True},
    )

    id = Column(String(36), primary_key=True)
    owner_id = Column(String(32), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    account_id = Column(String(36), nullable=False)
    observation_id = Column(String(36), nullable=False)
    source_namespace = Column(String(32), nullable=False)
    external_record_id = Column(String(255), nullable=True)
    instrument_code = Column(String(64), nullable=True)
    instrument_name = Column(String(160), nullable=False)
    asset_class = Column(String(48), nullable=False)
    quantity_decimal = Column(String(48), nullable=True)
    unit_value_decimal = Column(String(48), nullable=True)
    balance_decimal = Column(String(48), nullable=True)
    amount_original_decimal = Column(String(48), nullable=True)
    average_price_decimal = Column(String(48), nullable=True)
    cost_basis_status = Column(String(32), nullable=False, default="UNAVAILABLE_IN_SOURCE")
    currency_code = Column(String(3), nullable=False)
    as_of_date = Column(String(10), nullable=False)
    observed_at = Column(String(40), nullable=False)


class V4ResourceCoverageModel(Base):
    """Explicit coverage, freshness & limitations per resource, account, connection, and period."""

    __tablename__ = "v4_resource_coverage"
    __table_args__ = (
        CheckConstraint(
            "resource_kind IN ('ACCOUNTS', 'BALANCES', 'TRANSACTIONS', 'BILLS', 'INVESTMENTS', 'INVESTMENT_EVENTS')",
            name="ck_v4_cov_resource",
        ),
        CheckConstraint(
            "coverage_state IN ('AVAILABLE', 'EMPTY_CONFIRMED', 'UNAVAILABLE', 'NOT_QUERIED', 'PARTIAL', 'STALE', 'CONSENT_REVOKED', 'TEMPORARY_FAILURE', 'BLOCKED')",
            name="ck_v4_cov_state",
        ),
        CheckConstraint("freshness_state IN ('FRESH', 'STALE', 'UNKNOWN')", name="ck_v4_cov_freshness"),
        ForeignKeyConstraint(
            ["owner_id", "connection_id"], ["v4_connections.owner_id", "v4_connections.id"],
            ondelete="RESTRICT", name="fk_v4_cov_owner_connection",
        ),
        ForeignKeyConstraint(
            ["owner_id", "account_id"], ["v4_accounts.owner_id", "v4_accounts.id"],
            ondelete="RESTRICT", name="fk_v4_cov_owner_account",
        ),
        UniqueConstraint(
            "owner_id",
            "connection_id",
            "account_id",
            "resource_kind",
            name="uq_v4_cov_owner_conn_acct_resource",
        ),
        Index("ix_v4_cov_owner_state", "owner_id", "coverage_state"),
        {"keep_existing": True},
    )

    id = Column(String(36), primary_key=True)
    owner_id = Column(String(32), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    connection_id = Column(String(36), nullable=False)
    account_id = Column(String(36), nullable=False)
    source_namespace = Column(String(32), nullable=False)
    resource_kind = Column(String(32), nullable=False)
    coverage_state = Column(String(24), nullable=False)
    freshness_state = Column(String(16), nullable=False, default="FRESH")
    period_start = Column(String(10), nullable=True)
    period_end = Column(String(10), nullable=True)
    record_count = Column(Integer, nullable=False, default=0)
    reason_code = Column(String(64), nullable=True)
    limitations_json = Column(Text, nullable=False, default="[]")
    evaluated_at = Column(String(40), nullable=False)


class V4SyncRunModel(Base):
    """Explicit sync execution lifecycle: RUNNING, COMPLETED, PARTIAL, FAILED, INTERRUPTED."""

    __tablename__ = "v4_sync_runs"
    __table_args__ = (
        CheckConstraint(
            "status IN ('RUNNING', 'COMPLETED', 'PARTIAL', 'FAILED', 'INTERRUPTED')",
            name="ck_v4_sync_run_status",
        ),
        CheckConstraint(
            "transport_mode IN ('SIMULATED', 'LIVE_READ', 'FILE', 'HISTORICAL', 'LIVE_DISABLED')",
            name="ck_v4_sync_run_transport",
        ),
        UniqueConstraint("owner_id", "id", name="uq_v4_sync_runs_owner_id"),
        ForeignKeyConstraint(
            ["owner_id", "connection_id"], ["v4_connections.owner_id", "v4_connections.id"],
            ondelete="RESTRICT", name="fk_v4_sync_run_owner_conn",
        ),
        Index("ix_v4_sync_runs_owner_conn", "owner_id", "connection_id", "started_at"),
        {"keep_existing": True},
    )

    id = Column(String(36), primary_key=True)
    owner_id = Column(String(32), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    connection_id = Column(String(36), nullable=False)
    provider = Column(String(32), nullable=False)
    transport_mode = Column(String(24), nullable=False, default="SIMULATED")
    status = Column(String(16), nullable=False, default="RUNNING")
    requested_resources_json = Column(Text, nullable=False, default="[]")
    pages_completed = Column(Integer, nullable=False, default=0)
    records_ingested = Column(Integer, nullable=False, default=0)
    records_updated = Column(Integer, nullable=False, default=0)
    records_replayed = Column(Integer, nullable=False, default=0)
    error_code = Column(String(64), nullable=True)
    error_message = Column(String(240), nullable=True)
    started_at = Column(String(40), nullable=False)
    completed_at = Column(String(40), nullable=True)


class V4SyncCursorModel(Base):
    """Resumable pagination cursor committed atomically alongside each persisted page."""

    __tablename__ = "v4_sync_cursors"
    __table_args__ = (
        UniqueConstraint(
            "owner_id",
            "connection_id",
            "resource_kind",
            "external_account_id",
            name="uq_v4_sync_cursor_scope",
        ),
        ForeignKeyConstraint(
            ["owner_id", "connection_id"], ["v4_connections.owner_id", "v4_connections.id"],
            ondelete="RESTRICT", name="fk_v4_sync_cursor_owner_conn",
        ),
        ForeignKeyConstraint(
            ["owner_id", "sync_run_id"], ["v4_sync_runs.owner_id", "v4_sync_runs.id"],
            ondelete="RESTRICT", name="fk_v4_sync_cursor_owner_run",
        ),
        {"keep_existing": True},
    )

    id = Column(String(36), primary_key=True)
    owner_id = Column(String(32), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    connection_id = Column(String(36), nullable=False)
    resource_kind = Column(String(32), nullable=False)
    external_account_id = Column(String(128), nullable=False)
    cursor_token = Column(String(128), nullable=True)
    window_from_date = Column(String(10), nullable=True)
    last_page_completed = Column(Integer, nullable=False, default=0)
    sync_run_id = Column(String(36), nullable=True)
    updated_at = Column(String(40), nullable=False)


class V4InvestmentProbeModel(Base):
    """Sanitized read-only investment coverage diagnostic snapshot (zero private holdings/values)."""

    __tablename__ = "v4_investment_probes"
    __table_args__ = (
        CheckConstraint(
            "transport_mode IN ('SIMULATED', 'LIVE_READ')",
            name="ck_v4_inv_probe_transport",
        ),
        ForeignKeyConstraint(
            ["owner_id", "connection_id"],
            ["v4_connections.owner_id", "v4_connections.id"],
            ondelete="RESTRICT",
            name="fk_v4_inv_probe_owner_conn",
        ),
        Index("ix_v4_inv_probes_owner_conn", "owner_id", "connection_id", "probed_at"),
        {"keep_existing": True},
    )

    id = Column(String(36), primary_key=True)
    owner_id = Column(String(32), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    connection_id = Column(String(36), nullable=False)
    transport_mode = Column(String(24), nullable=False, default="LIVE_READ")
    coverage_verdict = Column(String(64), nullable=False)
    resources_endpoint_state = Column(String(64), nullable=False)
    summary_json = Column(Text, nullable=False)
    http_calls_used = Column(Integer, nullable=False, default=0)
    probed_at = Column(String(40), nullable=False)


class V4CategoryModel(Base):
    """Own FinAnalytics canonical taxonomy (explicit system defaults + owner-isolated custom categories)."""

    __tablename__ = "v4_categories"
    __table_args__ = (
        CheckConstraint(
            "default_economic_nature IN ('INCOME', 'EXPENSE', 'TRANSFER', 'CARD_PAYMENT', 'INVESTMENT', 'REFUND', 'IGNORE')",
            name="ck_v4_cat_default_nature",
        ),
        CheckConstraint(
            "(is_system = 1 AND owner_id IS NULL) OR (is_system = 0 AND owner_id IS NOT NULL)",
            name="ck_v4_cat_system_owner_scope",
        ),
        Index("ix_v4_categories_owner_archived", "owner_id", "archived"),
        {"keep_existing": True},
    )

    id = Column(String(64), primary_key=True)
    owner_id = Column(String(32), ForeignKey("users.id", ondelete="RESTRICT"), nullable=True)
    slug = Column(String(96), nullable=False)
    display_name = Column(String(120), nullable=False)
    parent_id = Column(String(64), ForeignKey("v4_categories.id", ondelete="RESTRICT"), nullable=True)
    default_economic_nature = Column(String(24), nullable=False)
    is_system = Column(Boolean, nullable=False, default=False)
    archived = Column(Boolean, nullable=False, default=False)
    revision = Column(Integer, nullable=False, default=1)
    created_at = Column(String(40), nullable=False)
    updated_at = Column(String(40), nullable=False)


class V4ExternalCategoryMappingModel(Base):
    """Versioned mapping from external provider taxonomies to global system FinAnalytics categories."""

    __tablename__ = "v4_external_category_mappings"
    __table_args__ = (
        CheckConstraint("mapping_quality IN ('EXACT', 'GENERIC', 'IGNORE')", name="ck_v4_ext_cat_quality"),
        UniqueConstraint(
            "source_namespace",
            "external_category_id",
            "mapping_version",
            name="uq_v4_ext_cat_ns_id_ver",
        ),
        {"keep_existing": True},
    )

    id = Column(String(36), primary_key=True)
    source_namespace = Column(String(32), nullable=False)
    external_category_id = Column(String(96), nullable=False)
    external_category_name = Column(String(120), nullable=False)
    canonical_category_id = Column(String(64), ForeignKey("v4_categories.id", ondelete="RESTRICT"), nullable=True)
    default_economic_nature = Column(String(24), nullable=True)
    mapping_quality = Column(String(16), nullable=False)
    mapping_version = Column(String(32), nullable=False)


class V4ClassificationRuleModel(Base):
    """Owner-approved deterministic classification rules."""

    __tablename__ = "v4_classification_rules"
    __table_args__ = (
        CheckConstraint("match_field IN ('MERCHANT', 'DESCRIPTION', 'ACCOUNT')", name="ck_v4_rule_field"),
        CheckConstraint("match_mode IN ('EXACT', 'CONTAINS', 'PREFIX')", name="ck_v4_rule_mode"),
        CheckConstraint(
            "target_economic_nature IN ('INCOME', 'EXPENSE', 'TRANSFER', 'CARD_PAYMENT', 'INVESTMENT', 'REFUND', 'IGNORE')",
            name="ck_v4_rule_nature",
        ),
        UniqueConstraint("owner_id", "id", name="uq_v4_rules_owner_id"),
        Index("ix_v4_rules_owner_active_prio", "owner_id", "is_active", "priority"),
        {"keep_existing": True},
    )

    id = Column(String(36), primary_key=True)
    owner_id = Column(String(32), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    match_field = Column(String(24), nullable=False)
    match_mode = Column(String(16), nullable=False)
    match_value = Column(String(160), nullable=False)
    target_economic_nature = Column(String(24), nullable=False)
    target_category_id = Column(String(64), ForeignKey("v4_categories.id", ondelete="RESTRICT"), nullable=True)
    priority = Column(Integer, nullable=False, default=100)
    is_active = Column(Boolean, nullable=False, default=True)
    created_at = Column(String(40), nullable=False)


class V4HolderMemoryModel(Base):
    """Per-owner deterministic learning memory seeded from confirmed holder decisions."""

    __tablename__ = "v4_holder_memory"
    __table_args__ = (
        UniqueConstraint("owner_id", "merchant_key", name="uq_v4_memory_owner_merchant"),
        Index("ix_v4_memory_owner_key", "owner_id", "merchant_key"),
        {"keep_existing": True},
    )

    id = Column(String(36), primary_key=True)
    owner_id = Column(String(32), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    merchant_key = Column(String(160), nullable=False)
    target_economic_nature = Column(String(24), nullable=False)
    target_category_id = Column(String(64), ForeignKey("v4_categories.id", ondelete="RESTRICT"), nullable=True)
    support_count = Column(Integer, nullable=False, default=1)
    conflict_count = Column(Integer, nullable=False, default=0)
    last_confirmed_at = Column(String(40), nullable=False)


class V4TransactionClassificationModel(Base):
    """Effective classification attached to stable `v4_transactions.id` (same owner enforced by DB FK)."""

    __tablename__ = "v4_transaction_classifications"
    __table_args__ = (
        CheckConstraint(
            "economic_nature IN ('INCOME', 'EXPENSE', 'TRANSFER', 'CARD_PAYMENT', 'INVESTMENT', 'REFUND', 'IGNORE', 'UNDECIDED')",
            name="ck_v4_tx_cls_nature",
        ),
        CheckConstraint(
            "classification_source IN ('USER_OVERRIDE', 'HOLDER_RULE', 'HOLDER_MEMORY', 'EXTERNAL_CATEGORY_MAPPED', 'ECONOMIC_DETERMINISTIC', 'ABSTAINED')",
            name="ck_v4_tx_cls_source",
        ),
        ForeignKeyConstraint(
            ["owner_id", "transaction_id"], ["v4_transactions.owner_id", "v4_transactions.id"],
            ondelete="RESTRICT", name="fk_v4_tx_cls_owner_tx",
        ),
        ForeignKeyConstraint(
            ["owner_id", "matched_rule_id"], ["v4_classification_rules.owner_id", "v4_classification_rules.id"],
            ondelete="RESTRICT", name="fk_v4_tx_cls_owner_rule",
        ),
        Index("ix_v4_tx_cls_owner_review", "owner_id", "needs_review"),
        {"keep_existing": True},
    )

    transaction_id = Column(String(36), primary_key=True)
    owner_id = Column(String(32), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    economic_nature = Column(String(24), nullable=False)
    category_id = Column(String(64), ForeignKey("v4_categories.id", ondelete="RESTRICT"), nullable=True)
    classification_source = Column(String(32), nullable=False)
    confidence_decimal = Column(String(16), nullable=True)
    needs_review = Column(Boolean, nullable=False, default=True)
    reason_code = Column(String(64), nullable=False)
    matched_rule_id = Column(String(36), nullable=True)
    decision_revision = Column(Integer, nullable=False, default=1)
    decided_by = Column(String(32), nullable=True)
    decided_at = Column(String(40), nullable=False)


class V4ClassificationEventModel(Base):
    """Append-only audit trail of classification decisions and holder overrides."""

    __tablename__ = "v4_classification_events"
    __table_args__ = (
        ForeignKeyConstraint(
            ["owner_id", "transaction_id"], ["v4_transactions.owner_id", "v4_transactions.id"],
            ondelete="RESTRICT", name="fk_v4_cls_ev_owner_tx",
        ),
        Index("ix_v4_cls_events_tx_rev", "transaction_id", "decision_revision"),
        {"keep_existing": True},
    )

    id = Column(String(36), primary_key=True)
    transaction_id = Column(String(36), nullable=False)
    owner_id = Column(String(32), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    decision_revision = Column(Integer, nullable=False)
    action = Column(String(32), nullable=False)
    before_json = Column(Text, nullable=True)
    after_json = Column(Text, nullable=False)
    actor_id = Column(String(32), nullable=True)
    reason = Column(String(240), nullable=True)
    occurred_at = Column(String(40), nullable=False)

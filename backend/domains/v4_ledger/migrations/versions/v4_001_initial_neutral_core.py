"""FinAnalytics V4 clean provider-agnostic financial core baseline (V4-01.2 + V4-02A).

Revision ID: v4_001
Revises: None
Create Date: 2027-01-01
"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa

revision = "v4_001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    # 1. Core user & security tables (minimal clean baseline for JWT auth on an empty SQLite)
    op.create_table(
        "users",
        sa.Column("id", sa.CHAR(32), primary_key=True),
        sa.Column("email", sa.String(255), nullable=False, unique=True),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("hashed_password", sa.String(255), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("is_verified", sa.Boolean(), nullable=False),
        sa.Column("role", sa.String(50), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_login_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_table(
        "security_session_versions",
        sa.Column("user_id", sa.CHAR(32), sa.ForeignKey("users.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("version", sa.Integer(), nullable=False, server_default="0"),
        sa.CheckConstraint("version >= 0", name="ck_security_version_nonnegative"),
    )
    op.create_table(
        "security_events",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("user_id", sa.CHAR(32), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("event", sa.String(32), nullable=False),
        sa.Column("occurred_at", sa.String(27), nullable=False),
        sa.CheckConstraint("event = 'PASSWORD_CHANGED'", name="ck_security_event"),
    )
    op.create_table(
        "security_password_attempts",
        sa.Column("user_id", sa.CHAR(32), sa.ForeignKey("users.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("attempts", sa.Integer(), nullable=False),
        sa.Column("window_started_at", sa.Integer(), nullable=False),
    )

    # 2. V4 schema metadata & owner authorizations
    op.create_table(
        "v4_schema_meta",
        sa.Column("key", sa.String(64), primary_key=True),
        sa.Column("value", sa.String(255), nullable=False),
        sa.Column("updated_at", sa.String(40), nullable=False),
    )
    op.create_table(
        "v4_owner_authorizations",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("owner_id", sa.String(32), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("scope_kind", sa.String(48), nullable=False),
        sa.Column("capabilities_json", sa.Text(), nullable=False),
        sa.Column("state", sa.String(16), nullable=False),
        sa.Column("valid_until", sa.String(40), nullable=True),
        sa.Column("revoked_at", sa.String(40), nullable=True),
        sa.Column("created_at", sa.String(40), nullable=False),
        sa.CheckConstraint("state IN ('ACTIVE', 'REVOKED', 'EXPIRED')", name="ck_v4_owner_auth_state"),
    )
    op.create_index("ix_v4_owner_auth_owner_state", "v4_owner_authorizations", ["owner_id", "state"])

    # 3. Connections, canonical accounts, and revocable external account links
    op.create_table(
        "v4_connections",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("owner_id", sa.String(32), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("provider", sa.String(32), nullable=False),
        sa.Column("external_item_id", sa.String(128), nullable=False),
        sa.Column("institution_name", sa.String(120), nullable=False),
        sa.Column("institution_code", sa.String(32), nullable=True),
        sa.Column("connector_kind", sa.String(48), nullable=False),
        sa.Column("transport_mode", sa.String(24), nullable=False),
        sa.Column("authorized_resources_json", sa.Text(), nullable=False),
        sa.Column("consent_state", sa.String(24), nullable=False),
        sa.Column("consent_granted_at", sa.String(40), nullable=True),
        sa.Column("consent_expires_at", sa.String(40), nullable=True),
        sa.Column("consent_revoked_at", sa.String(40), nullable=True),
        sa.Column("last_synced_at", sa.String(40), nullable=True),
        sa.Column("created_at", sa.String(40), nullable=False),
        sa.Column("updated_at", sa.String(40), nullable=False),
        sa.UniqueConstraint("owner_id", "id", name="uq_v4_connections_owner_id"),
        sa.UniqueConstraint("owner_id", "provider", "external_item_id", name="uq_v4_conn_owner_provider_item"),
        sa.CheckConstraint(
            "consent_state IN ('ACTIVE', 'EXPIRED', 'REVOKED', 'LOGIN_ERROR', 'UNVERIFIED', 'STATIC_FILE')",
            name="ck_v4_connection_consent_state",
        ),
        sa.CheckConstraint(
            "transport_mode IN ('SIMULATED', 'FILE', 'HISTORICAL', 'LIVE_DISABLED')",
            name="ck_v4_connection_transport_mode",
        ),
    )
    op.create_index("ix_v4_connections_owner_provider", "v4_connections", ["owner_id", "provider"])

    op.create_table(
        "v4_accounts",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("owner_id", sa.String(32), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("account_type", sa.String(24), nullable=False),
        sa.Column("currency_code", sa.String(3), nullable=False),
        sa.Column("institution_name", sa.String(120), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.String(40), nullable=False),
        sa.Column("updated_at", sa.String(40), nullable=False),
        sa.UniqueConstraint("owner_id", "id", name="uq_v4_accounts_owner_id"),
        sa.CheckConstraint(
            "account_type IN ('CHECKING', 'SAVINGS', 'CREDIT_CARD', 'INVESTMENT', 'CASH')",
            name="ck_v4_account_type",
        ),
        sa.CheckConstraint("length(currency_code) = 3", name="ck_v4_account_currency_iso"),
    )
    op.create_index("ix_v4_accounts_owner_active", "v4_accounts", ["owner_id", "is_active"])

    op.create_table(
        "v4_account_external_links",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("owner_id", sa.String(32), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("account_id", sa.String(36), nullable=False),
        sa.Column("connection_id", sa.String(36), nullable=False),
        sa.Column("source_namespace", sa.String(32), nullable=False),
        sa.Column("external_account_id", sa.String(128), nullable=False),
        sa.Column("external_account_number_masked", sa.String(64), nullable=True),
        sa.Column("currency_code", sa.String(3), nullable=False),
        sa.Column("link_state", sa.String(16), nullable=False),
        sa.Column("linked_at", sa.String(40), nullable=False),
        sa.Column("revoked_at", sa.String(40), nullable=True),
        sa.ForeignKeyConstraint(
            ["owner_id", "account_id"], ["v4_accounts.owner_id", "v4_accounts.id"],
            ondelete="RESTRICT", name="fk_v4_links_owner_account",
        ),
        sa.ForeignKeyConstraint(
            ["owner_id", "connection_id"], ["v4_connections.owner_id", "v4_connections.id"],
            ondelete="RESTRICT", name="fk_v4_links_owner_connection",
        ),
        sa.CheckConstraint("link_state IN ('ACTIVE', 'REVOKED', 'SUPERSEDED')", name="ck_v4_link_state"),
    )
    op.create_index(
        "ux_v4_active_external_account",
        "v4_account_external_links",
        ["owner_id", "source_namespace", "connection_id", "external_account_id"],
        unique=True,
        sqlite_where=sa.text("link_state = 'ACTIVE'"),
    )
    op.create_index("ix_v4_links_owner_account", "v4_account_external_links", ["owner_id", "account_id"])

    # 4. Append-only observations (scoped by connection_id!), observed balances, canonical transactions, revisions
    op.create_table(
        "v4_observations",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("owner_id", sa.String(32), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("connection_id", sa.String(36), nullable=False),
        sa.Column("account_id", sa.String(36), nullable=False),
        sa.Column("source_namespace", sa.String(32), nullable=False),
        sa.Column("resource_kind", sa.String(32), nullable=False),
        sa.Column("external_record_id", sa.String(255), nullable=True),
        sa.Column("provider_id", sa.String(255), nullable=True),
        sa.Column("idempotency_hash", sa.String(64), nullable=False),
        sa.Column("raw_payload_json", sa.Text(), nullable=False),
        sa.Column("observed_at", sa.String(40), nullable=False),
        sa.Column("retrieved_at", sa.String(40), nullable=False),
        sa.Column("freshness_state", sa.String(24), nullable=False),
        sa.Column("supersedes_observation_id", sa.String(36), nullable=True),
        sa.UniqueConstraint("owner_id", "id", name="uq_v4_observations_owner_id"),
        sa.UniqueConstraint(
            "owner_id", "connection_id", "source_namespace", "idempotency_hash",
            name="uq_v4_obs_idempotency",
        ),
        sa.ForeignKeyConstraint(
            ["owner_id", "connection_id"], ["v4_connections.owner_id", "v4_connections.id"],
            ondelete="RESTRICT", name="fk_v4_obs_owner_connection",
        ),
        sa.ForeignKeyConstraint(
            ["owner_id", "account_id"], ["v4_accounts.owner_id", "v4_accounts.id"],
            ondelete="RESTRICT", name="fk_v4_obs_owner_account",
        ),
        sa.ForeignKeyConstraint(
            ["owner_id", "supersedes_observation_id"], ["v4_observations.owner_id", "v4_observations.id"],
            ondelete="RESTRICT", name="fk_v4_obs_owner_supersedes",
        ),
        sa.CheckConstraint(
            "resource_kind IN ('TRANSACTION', 'BALANCE', 'INVESTMENT_POSITION', 'INVESTMENT_EVENT', 'BILL')",
            name="ck_v4_obs_resource_kind",
        ),
    )
    op.create_index("ix_v4_obs_owner_account_kind", "v4_observations", ["owner_id", "account_id", "resource_kind"])

    op.create_table(
        "v4_account_balances",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("owner_id", sa.String(32), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("connection_id", sa.String(36), nullable=False),
        sa.Column("account_id", sa.String(36), nullable=False),
        sa.Column("observation_id", sa.String(36), nullable=False),
        sa.Column("source_namespace", sa.String(32), nullable=False),
        sa.Column("balance_type", sa.String(32), nullable=False),
        sa.Column("amount_decimal", sa.String(48), nullable=True),
        sa.Column("currency_code", sa.String(3), nullable=False),
        sa.Column("reference_at", sa.String(40), nullable=False),
        sa.Column("availability_state", sa.String(24), nullable=False),
        sa.Column("freshness_state", sa.String(16), nullable=False),
        sa.Column("observed_at", sa.String(40), nullable=False),
        sa.UniqueConstraint("observation_id", name="uq_v4_bal_observation"),
        sa.ForeignKeyConstraint(
            ["owner_id", "connection_id"], ["v4_connections.owner_id", "v4_connections.id"],
            ondelete="RESTRICT", name="fk_v4_bal_owner_connection",
        ),
        sa.ForeignKeyConstraint(
            ["owner_id", "account_id"], ["v4_accounts.owner_id", "v4_accounts.id"],
            ondelete="RESTRICT", name="fk_v4_bal_owner_account",
        ),
        sa.ForeignKeyConstraint(
            ["owner_id", "observation_id"], ["v4_observations.owner_id", "v4_observations.id"],
            ondelete="RESTRICT", name="fk_v4_bal_owner_obs",
        ),
        sa.CheckConstraint(
            "balance_type IN ('BANK_CURRENT', 'BANK_AVAILABLE', 'CREDIT_CARD_CURRENT', 'CREDIT_LIMIT', 'AVAILABLE_CREDIT_LIMIT', 'INVESTMENT_TOTAL')",
            name="ck_v4_bal_type",
        ),
        sa.CheckConstraint("length(currency_code) = 3", name="ck_v4_bal_currency_iso"),
        sa.CheckConstraint(
            "availability_state IN ('AVAILABLE', 'UNAVAILABLE_IN_SOURCE', 'STALE')",
            name="ck_v4_bal_avail",
        ),
        sa.CheckConstraint("freshness_state IN ('FRESH', 'STALE', 'UNKNOWN')", name="ck_v4_bal_freshness"),
    )
    op.create_index("ix_v4_bal_owner_acct_type", "v4_account_balances", ["owner_id", "account_id", "balance_type", "reference_at"])

    op.create_table(
        "v4_transactions",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("owner_id", sa.String(32), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("account_id", sa.String(36), nullable=False),
        sa.Column("connection_id", sa.String(36), nullable=False),
        sa.Column("latest_observation_id", sa.String(36), nullable=False),
        sa.Column("source_namespace", sa.String(32), nullable=False),
        sa.Column("external_record_id", sa.String(255), nullable=True),
        sa.Column("provider_id", sa.String(255), nullable=True),
        sa.Column("occurred_on", sa.String(10), nullable=False),
        sa.Column("purchase_date", sa.String(10), nullable=True),
        sa.Column("posted_on", sa.String(10), nullable=True),
        sa.Column("official_due_date", sa.String(10), nullable=True),
        sa.Column("competence_month", sa.String(7), nullable=False),
        sa.Column("amount_decimal", sa.String(48), nullable=False),
        sa.Column("currency_code", sa.String(3), nullable=False),
        sa.Column("direction", sa.String(10), nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("raw_status", sa.String(64), nullable=False),
        sa.Column("status_interpretation", sa.String(32), nullable=False),
        sa.Column("raw_description", sa.String(240), nullable=False),
        sa.Column("merchant_name", sa.String(160), nullable=True),
        sa.Column("raw_provider_category_id", sa.String(96), nullable=True),
        sa.Column("raw_provider_category_name", sa.String(120), nullable=True),
        sa.Column("installment_number", sa.Integer(), nullable=True),
        sa.Column("total_installments", sa.Integer(), nullable=True),
        sa.Column("bill_external_id", sa.String(128), nullable=True),
        sa.Column("reconciliation_flag", sa.String(32), nullable=False),
        sa.Column("reconciliation_peer_id", sa.String(36), nullable=True),
        sa.Column("source_updated_at", sa.String(40), nullable=True),
        sa.Column("source_version", sa.Integer(), nullable=True),
        sa.Column("last_retrieved_at", sa.String(40), nullable=False),
        sa.Column("last_as_of_date", sa.String(10), nullable=True),
        sa.Column("revision", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.String(40), nullable=False),
        sa.Column("updated_at", sa.String(40), nullable=False),
        sa.UniqueConstraint("owner_id", "id", name="uq_v4_transactions_owner_id"),
        sa.ForeignKeyConstraint(
            ["owner_id", "account_id"], ["v4_accounts.owner_id", "v4_accounts.id"],
            ondelete="RESTRICT", name="fk_v4_tx_owner_account",
        ),
        sa.ForeignKeyConstraint(
            ["owner_id", "connection_id"], ["v4_connections.owner_id", "v4_connections.id"],
            ondelete="RESTRICT", name="fk_v4_tx_owner_connection",
        ),
        sa.ForeignKeyConstraint(
            ["owner_id", "latest_observation_id"], ["v4_observations.owner_id", "v4_observations.id"],
            ondelete="RESTRICT", name="fk_v4_tx_owner_latest_obs",
        ),
        sa.ForeignKeyConstraint(
            ["owner_id", "reconciliation_peer_id"], ["v4_transactions.owner_id", "v4_transactions.id"],
            ondelete="RESTRICT", name="fk_v4_tx_owner_rec_peer",
        ),
        sa.CheckConstraint("direction IN ('DEBIT', 'CREDIT')", name="ck_v4_tx_direction"),
        sa.CheckConstraint("status IN ('POSTED', 'PENDING', 'CANCELLED', 'UNKNOWN')", name="ck_v4_tx_status"),
        sa.CheckConstraint(
            "status_interpretation IN ('CONFIRMED_POSTED', 'OBSERVED_FUTURE_INSTALLMENT', 'PENDING_IN_FLIGHT', 'PENDING_UNVERIFIED_HISTORY', 'CANCELLED_BY_SOURCE', 'EXTERNAL_STATUS_UNKNOWN')",
            name="ck_v4_tx_status_interp",
        ),
        sa.CheckConstraint("length(currency_code) = 3", name="ck_v4_tx_currency_iso"),
        sa.CheckConstraint(
            "reconciliation_flag IN ('NONE', 'PROBABLE_DUPLICATE', 'RECONNECTION_CANDIDATE', 'TRANSFER_CANDIDATE', 'CARD_PAYMENT_CANDIDATE', 'ORDER_CONFLICT')",
            name="ck_v4_tx_rec_flag",
        ),
    )
    op.create_index(
        "ux_v4_tx_canonical_source_identity",
        "v4_transactions",
        ["owner_id", "connection_id", "account_id", "source_namespace", "external_record_id"],
        unique=True,
        sqlite_where=sa.text("external_record_id IS NOT NULL"),
    )
    op.create_index("ix_v4_tx_owner_date", "v4_transactions", ["owner_id", "occurred_on"])
    op.create_index("ix_v4_tx_owner_account_month", "v4_transactions", ["owner_id", "account_id", "competence_month"])

    op.create_table(
        "v4_transaction_revisions",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("transaction_id", sa.String(36), nullable=False),
        sa.Column("owner_id", sa.String(32), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("revision_number", sa.Integer(), nullable=False),
        sa.Column("observation_id", sa.String(36), nullable=False),
        sa.Column("changed_fields_json", sa.Text(), nullable=False),
        sa.Column("before_json", sa.Text(), nullable=False),
        sa.Column("after_json", sa.Text(), nullable=False),
        sa.Column("recorded_at", sa.String(40), nullable=False),
        sa.UniqueConstraint("transaction_id", "revision_number", name="uq_v4_tx_rev_tx_num"),
        sa.ForeignKeyConstraint(
            ["owner_id", "transaction_id"], ["v4_transactions.owner_id", "v4_transactions.id"],
            ondelete="RESTRICT", name="fk_v4_tx_rev_owner_tx",
        ),
        sa.ForeignKeyConstraint(
            ["owner_id", "observation_id"], ["v4_observations.owner_id", "v4_observations.id"],
            ondelete="RESTRICT", name="fk_v4_tx_rev_owner_obs",
        ),
    )
    op.create_index("ix_v4_tx_rev_owner_tx", "v4_transaction_revisions", ["owner_id", "transaction_id"])

    op.create_table(
        "v4_investment_observations",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("owner_id", sa.String(32), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("account_id", sa.String(36), nullable=False),
        sa.Column("observation_id", sa.String(36), nullable=False),
        sa.Column("source_namespace", sa.String(32), nullable=False),
        sa.Column("external_record_id", sa.String(255), nullable=True),
        sa.Column("instrument_code", sa.String(64), nullable=True),
        sa.Column("instrument_name", sa.String(160), nullable=False),
        sa.Column("asset_class", sa.String(48), nullable=False),
        sa.Column("quantity_decimal", sa.String(48), nullable=True),
        sa.Column("unit_value_decimal", sa.String(48), nullable=True),
        sa.Column("balance_decimal", sa.String(48), nullable=True),
        sa.Column("amount_original_decimal", sa.String(48), nullable=True),
        sa.Column("average_price_decimal", sa.String(48), nullable=True),
        sa.Column("cost_basis_status", sa.String(32), nullable=False),
        sa.Column("currency_code", sa.String(3), nullable=False),
        sa.Column("as_of_date", sa.String(10), nullable=False),
        sa.Column("observed_at", sa.String(40), nullable=False),
        sa.UniqueConstraint("observation_id", name="uq_v4_inv_observation"),
        sa.ForeignKeyConstraint(
            ["owner_id", "account_id"], ["v4_accounts.owner_id", "v4_accounts.id"],
            ondelete="RESTRICT", name="fk_v4_inv_owner_account",
        ),
        sa.ForeignKeyConstraint(
            ["owner_id", "observation_id"], ["v4_observations.owner_id", "v4_observations.id"],
            ondelete="RESTRICT", name="fk_v4_inv_owner_obs",
        ),
        sa.CheckConstraint(
            "cost_basis_status IN ('AVAILABLE', 'UNAVAILABLE_IN_SOURCE')",
            name="ck_v4_inv_cost_basis_status",
        ),
    )
    op.create_index("ix_v4_inv_owner_account", "v4_investment_observations", ["owner_id", "account_id"])

    op.create_table(
        "v4_resource_coverage",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("owner_id", sa.String(32), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("connection_id", sa.String(36), nullable=False),
        sa.Column("account_id", sa.String(36), nullable=False),
        sa.Column("source_namespace", sa.String(32), nullable=False),
        sa.Column("resource_kind", sa.String(32), nullable=False),
        sa.Column("coverage_state", sa.String(24), nullable=False),
        sa.Column("freshness_state", sa.String(16), nullable=False),
        sa.Column("period_start", sa.String(10), nullable=True),
        sa.Column("period_end", sa.String(10), nullable=True),
        sa.Column("record_count", sa.Integer(), nullable=False),
        sa.Column("reason_code", sa.String(64), nullable=True),
        sa.Column("limitations_json", sa.Text(), nullable=False),
        sa.Column("evaluated_at", sa.String(40), nullable=False),
        sa.UniqueConstraint(
            "owner_id", "connection_id", "account_id", "resource_kind",
            name="uq_v4_cov_owner_conn_acct_resource",
        ),
        sa.ForeignKeyConstraint(
            ["owner_id", "connection_id"], ["v4_connections.owner_id", "v4_connections.id"],
            ondelete="RESTRICT", name="fk_v4_cov_owner_connection",
        ),
        sa.ForeignKeyConstraint(
            ["owner_id", "account_id"], ["v4_accounts.owner_id", "v4_accounts.id"],
            ondelete="RESTRICT", name="fk_v4_cov_owner_account",
        ),
        sa.CheckConstraint(
            "resource_kind IN ('ACCOUNTS', 'BALANCES', 'TRANSACTIONS', 'BILLS', 'INVESTMENTS', 'INVESTMENT_EVENTS')",
            name="ck_v4_cov_resource",
        ),
        sa.CheckConstraint(
            "coverage_state IN ('AVAILABLE', 'EMPTY_CONFIRMED', 'UNAVAILABLE', 'NOT_QUERIED', 'PARTIAL', 'STALE', 'CONSENT_REVOKED', 'TEMPORARY_FAILURE', 'BLOCKED')",
            name="ck_v4_cov_state",
        ),
        sa.CheckConstraint("freshness_state IN ('FRESH', 'STALE', 'UNKNOWN')", name="ck_v4_cov_freshness"),
    )
    op.create_index("ix_v4_cov_owner_state", "v4_resource_coverage", ["owner_id", "coverage_state"])

    # 5. Paginated sync runs & resumable cursors
    op.create_table(
        "v4_sync_runs",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("owner_id", sa.String(32), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("connection_id", sa.String(36), nullable=False),
        sa.Column("provider", sa.String(32), nullable=False),
        sa.Column("transport_mode", sa.String(24), nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("requested_resources_json", sa.Text(), nullable=False),
        sa.Column("pages_completed", sa.Integer(), nullable=False),
        sa.Column("records_ingested", sa.Integer(), nullable=False),
        sa.Column("records_updated", sa.Integer(), nullable=False),
        sa.Column("records_replayed", sa.Integer(), nullable=False),
        sa.Column("error_code", sa.String(64), nullable=True),
        sa.Column("error_message", sa.String(240), nullable=True),
        sa.Column("started_at", sa.String(40), nullable=False),
        sa.Column("completed_at", sa.String(40), nullable=True),
        sa.UniqueConstraint("owner_id", "id", name="uq_v4_sync_runs_owner_id"),
        sa.ForeignKeyConstraint(
            ["owner_id", "connection_id"], ["v4_connections.owner_id", "v4_connections.id"],
            ondelete="RESTRICT", name="fk_v4_sync_run_owner_conn",
        ),
        sa.CheckConstraint(
            "status IN ('RUNNING', 'COMPLETED', 'PARTIAL', 'FAILED', 'INTERRUPTED')",
            name="ck_v4_sync_run_status",
        ),
        sa.CheckConstraint(
            "transport_mode IN ('SIMULATED', 'FILE', 'HISTORICAL', 'LIVE_DISABLED')",
            name="ck_v4_sync_run_transport",
        ),
    )
    op.create_index("ix_v4_sync_runs_owner_conn", "v4_sync_runs", ["owner_id", "connection_id", "started_at"])

    op.create_table(
        "v4_sync_cursors",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("owner_id", sa.String(32), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("connection_id", sa.String(36), nullable=False),
        sa.Column("resource_kind", sa.String(32), nullable=False),
        sa.Column("external_account_id", sa.String(128), nullable=False),
        sa.Column("cursor_token", sa.String(128), nullable=True),
        sa.Column("last_page_completed", sa.Integer(), nullable=False),
        sa.Column("sync_run_id", sa.String(36), nullable=True),
        sa.Column("updated_at", sa.String(40), nullable=False),
        sa.UniqueConstraint(
            "owner_id", "connection_id", "resource_kind", "external_account_id",
            name="uq_v4_sync_cursor_scope",
        ),
        sa.ForeignKeyConstraint(
            ["owner_id", "connection_id"], ["v4_connections.owner_id", "v4_connections.id"],
            ondelete="RESTRICT", name="fk_v4_sync_cursor_owner_conn",
        ),
        sa.ForeignKeyConstraint(
            ["owner_id", "sync_run_id"], ["v4_sync_runs.owner_id", "v4_sync_runs.id"],
            ondelete="RESTRICT", name="fk_v4_sync_cursor_owner_run",
        ),
    )

    # 6. Taxonomy, external mappings, rules, holder memory, classifications, and append-only events
    op.create_table(
        "v4_categories",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column("owner_id", sa.String(32), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=True),
        sa.Column("slug", sa.String(96), nullable=False),
        sa.Column("display_name", sa.String(120), nullable=False),
        sa.Column("parent_id", sa.String(64), sa.ForeignKey("v4_categories.id", ondelete="RESTRICT"), nullable=True),
        sa.Column("default_economic_nature", sa.String(24), nullable=False),
        sa.Column("is_system", sa.Boolean(), nullable=False),
        sa.Column("archived", sa.Boolean(), nullable=False),
        sa.Column("revision", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.String(40), nullable=False),
        sa.Column("updated_at", sa.String(40), nullable=False),
        sa.CheckConstraint(
            "default_economic_nature IN ('INCOME', 'EXPENSE', 'TRANSFER', 'CARD_PAYMENT', 'INVESTMENT', 'REFUND', 'IGNORE')",
            name="ck_v4_cat_default_nature",
        ),
        sa.CheckConstraint(
            "(is_system = 1 AND owner_id IS NULL) OR (is_system = 0 AND owner_id IS NOT NULL)",
            name="ck_v4_cat_system_owner_scope",
        ),
    )
    op.create_index("ix_v4_categories_owner_archived", "v4_categories", ["owner_id", "archived"])

    op.create_table(
        "v4_external_category_mappings",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("source_namespace", sa.String(32), nullable=False),
        sa.Column("external_category_id", sa.String(96), nullable=False),
        sa.Column("external_category_name", sa.String(120), nullable=False),
        sa.Column("canonical_category_id", sa.String(64), sa.ForeignKey("v4_categories.id", ondelete="RESTRICT"), nullable=True),
        sa.Column("default_economic_nature", sa.String(24), nullable=True),
        sa.Column("mapping_quality", sa.String(16), nullable=False),
        sa.Column("mapping_version", sa.String(32), nullable=False),
        sa.UniqueConstraint("source_namespace", "external_category_id", "mapping_version", name="uq_v4_ext_cat_ns_id_ver"),
        sa.CheckConstraint("mapping_quality IN ('EXACT', 'GENERIC', 'IGNORE')", name="ck_v4_ext_cat_quality"),
    )

    op.create_table(
        "v4_classification_rules",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("owner_id", sa.String(32), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("match_field", sa.String(24), nullable=False),
        sa.Column("match_mode", sa.String(16), nullable=False),
        sa.Column("match_value", sa.String(160), nullable=False),
        sa.Column("target_economic_nature", sa.String(24), nullable=False),
        sa.Column("target_category_id", sa.String(64), sa.ForeignKey("v4_categories.id", ondelete="RESTRICT"), nullable=True),
        sa.Column("priority", sa.Integer(), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.String(40), nullable=False),
        sa.UniqueConstraint("owner_id", "id", name="uq_v4_rules_owner_id"),
        sa.CheckConstraint("match_field IN ('MERCHANT', 'DESCRIPTION', 'ACCOUNT')", name="ck_v4_rule_field"),
        sa.CheckConstraint("match_mode IN ('EXACT', 'CONTAINS', 'PREFIX')", name="ck_v4_rule_mode"),
        sa.CheckConstraint(
            "target_economic_nature IN ('INCOME', 'EXPENSE', 'TRANSFER', 'CARD_PAYMENT', 'INVESTMENT', 'REFUND', 'IGNORE')",
            name="ck_v4_rule_nature",
        ),
    )
    op.create_index("ix_v4_rules_owner_active_prio", "v4_classification_rules", ["owner_id", "is_active", "priority"])

    op.create_table(
        "v4_holder_memory",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("owner_id", sa.String(32), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("merchant_key", sa.String(160), nullable=False),
        sa.Column("target_economic_nature", sa.String(24), nullable=False),
        sa.Column("target_category_id", sa.String(64), sa.ForeignKey("v4_categories.id", ondelete="RESTRICT"), nullable=True),
        sa.Column("support_count", sa.Integer(), nullable=False),
        sa.Column("conflict_count", sa.Integer(), nullable=False),
        sa.Column("last_confirmed_at", sa.String(40), nullable=False),
        sa.UniqueConstraint("owner_id", "merchant_key", name="uq_v4_memory_owner_merchant"),
    )
    op.create_index("ix_v4_memory_owner_key", "v4_holder_memory", ["owner_id", "merchant_key"])

    op.create_table(
        "v4_transaction_classifications",
        sa.Column("transaction_id", sa.String(36), primary_key=True),
        sa.Column("owner_id", sa.String(32), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("economic_nature", sa.String(24), nullable=False),
        sa.Column("category_id", sa.String(64), sa.ForeignKey("v4_categories.id", ondelete="RESTRICT"), nullable=True),
        sa.Column("classification_source", sa.String(32), nullable=False),
        sa.Column("confidence_decimal", sa.String(16), nullable=True),
        sa.Column("needs_review", sa.Boolean(), nullable=False),
        sa.Column("reason_code", sa.String(64), nullable=False),
        sa.Column("matched_rule_id", sa.String(36), nullable=True),
        sa.Column("decision_revision", sa.Integer(), nullable=False),
        sa.Column("decided_by", sa.String(32), nullable=True),
        sa.Column("decided_at", sa.String(40), nullable=False),
        sa.ForeignKeyConstraint(
            ["owner_id", "transaction_id"], ["v4_transactions.owner_id", "v4_transactions.id"],
            ondelete="RESTRICT", name="fk_v4_tx_cls_owner_tx",
        ),
        sa.ForeignKeyConstraint(
            ["owner_id", "matched_rule_id"], ["v4_classification_rules.owner_id", "v4_classification_rules.id"],
            ondelete="RESTRICT", name="fk_v4_tx_cls_owner_rule",
        ),
        sa.CheckConstraint(
            "economic_nature IN ('INCOME', 'EXPENSE', 'TRANSFER', 'CARD_PAYMENT', 'INVESTMENT', 'REFUND', 'IGNORE', 'UNDECIDED')",
            name="ck_v4_tx_cls_nature",
        ),
        sa.CheckConstraint(
            "classification_source IN ('USER_OVERRIDE', 'HOLDER_RULE', 'HOLDER_MEMORY', 'EXTERNAL_CATEGORY_MAPPED', 'ECONOMIC_DETERMINISTIC', 'ABSTAINED')",
            name="ck_v4_tx_cls_source",
        ),
    )
    op.create_index("ix_v4_tx_cls_owner_review", "v4_transaction_classifications", ["owner_id", "needs_review"])

    op.create_table(
        "v4_classification_events",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("transaction_id", sa.String(36), nullable=False),
        sa.Column("owner_id", sa.String(32), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("decision_revision", sa.Integer(), nullable=False),
        sa.Column("action", sa.String(32), nullable=False),
        sa.Column("before_json", sa.Text(), nullable=True),
        sa.Column("after_json", sa.Text(), nullable=False),
        sa.Column("actor_id", sa.String(32), nullable=True),
        sa.Column("reason", sa.String(240), nullable=True),
        sa.Column("occurred_at", sa.String(40), nullable=False),
        sa.ForeignKeyConstraint(
            ["owner_id", "transaction_id"], ["v4_transactions.owner_id", "v4_transactions.id"],
            ondelete="RESTRICT", name="fk_v4_cls_ev_owner_tx",
        ),
    )
    op.create_index("ix_v4_cls_events_tx_rev", "v4_classification_events", ["transaction_id", "decision_revision"])

    # 7. Append-only RAW/audit triggers & COMPLETE cross-owner taxonomy triggers (INSERT + UPDATE)
    triggers = (
        # Append-only protections
        "CREATE TRIGGER tr_v4_observations_no_update BEFORE UPDATE ON v4_observations "
        "BEGIN SELECT RAISE(ABORT, 'v4_observations is append-only'); END",
        "CREATE TRIGGER tr_v4_observations_no_delete BEFORE DELETE ON v4_observations "
        "BEGIN SELECT RAISE(ABORT, 'v4_observations is append-only'); END",
        "CREATE TRIGGER tr_v4_tx_revisions_no_update BEFORE UPDATE ON v4_transaction_revisions "
        "BEGIN SELECT RAISE(ABORT, 'v4_transaction_revisions is append-only'); END",
        "CREATE TRIGGER tr_v4_tx_revisions_no_delete BEFORE DELETE ON v4_transaction_revisions "
        "BEGIN SELECT RAISE(ABORT, 'v4_transaction_revisions is append-only'); END",
        "CREATE TRIGGER tr_v4_cls_events_no_update BEFORE UPDATE ON v4_classification_events "
        "BEGIN SELECT RAISE(ABORT, 'v4_classification_events is append-only'); END",
        "CREATE TRIGGER tr_v4_cls_events_no_delete BEFORE DELETE ON v4_classification_events "
        "BEGIN SELECT RAISE(ABORT, 'v4_classification_events is append-only'); END",
        # v4_categories parent_id isolation (INSERT & UPDATE) + system category boundary
        "CREATE TRIGGER tr_v4_categories_parent_owner_ins BEFORE INSERT ON v4_categories "
        "WHEN NEW.parent_id IS NOT NULL AND ("
        "NEW.parent_id = NEW.id OR NOT EXISTS ("
        "SELECT 1 FROM v4_categories p WHERE p.id = NEW.parent_id AND ("
        "(NEW.owner_id IS NULL AND p.owner_id IS NULL AND p.is_system = 1) "
        "OR (NEW.owner_id IS NOT NULL AND ((p.owner_id IS NULL AND p.is_system = 1) OR p.owner_id = NEW.owner_id))"
        "))) BEGIN SELECT RAISE(ABORT, 'cross-owner or invalid parent category forbidden'); END",
        "CREATE TRIGGER tr_v4_categories_parent_owner_upd BEFORE UPDATE ON v4_categories "
        "WHEN (NEW.parent_id IS NOT NULL AND ("
        "NEW.parent_id = NEW.id OR NOT EXISTS ("
        "SELECT 1 FROM v4_categories p WHERE p.id = NEW.parent_id AND ("
        "(NEW.owner_id IS NULL AND p.owner_id IS NULL AND p.is_system = 1) "
        "OR (NEW.owner_id IS NOT NULL AND ((p.owner_id IS NULL AND p.is_system = 1) OR p.owner_id = NEW.owner_id))"
        ")))) OR (NEW.owner_id IS NOT OLD.owner_id AND ("
        "EXISTS (SELECT 1 FROM v4_categories c WHERE c.parent_id = OLD.id AND NEW.owner_id IS NOT NULL AND (c.owner_id IS NULL OR c.owner_id != NEW.owner_id)) "
        "OR EXISTS (SELECT 1 FROM v4_classification_rules r WHERE r.target_category_id = OLD.id AND NEW.owner_id IS NOT NULL AND r.owner_id != NEW.owner_id) "
        "OR EXISTS (SELECT 1 FROM v4_holder_memory m WHERE m.target_category_id = OLD.id AND NEW.owner_id IS NOT NULL AND m.owner_id != NEW.owner_id) "
        "OR EXISTS (SELECT 1 FROM v4_transaction_classifications tc WHERE tc.category_id = OLD.id AND NEW.owner_id IS NOT NULL AND tc.owner_id != NEW.owner_id) "
        "OR EXISTS (SELECT 1 FROM v4_external_category_mappings em WHERE em.canonical_category_id = OLD.id AND NEW.owner_id IS NOT NULL)"
        ")) BEGIN SELECT RAISE(ABORT, 'cross-owner or invalid category update forbidden'); END",
        # v4_transaction_classifications category_id isolation (INSERT & UPDATE)
        "CREATE TRIGGER tr_v4_tx_cls_cat_owner_ins BEFORE INSERT ON v4_transaction_classifications "
        "WHEN NEW.category_id IS NOT NULL AND NOT EXISTS ("
        "SELECT 1 FROM v4_categories c WHERE c.id = NEW.category_id AND ((c.owner_id IS NULL AND c.is_system = 1) OR c.owner_id = NEW.owner_id)"
        ") BEGIN SELECT RAISE(ABORT, 'cross-owner category forbidden'); END",
        "CREATE TRIGGER tr_v4_tx_cls_cat_owner_upd BEFORE UPDATE ON v4_transaction_classifications "
        "WHEN NEW.category_id IS NOT NULL AND NOT EXISTS ("
        "SELECT 1 FROM v4_categories c WHERE c.id = NEW.category_id AND ((c.owner_id IS NULL AND c.is_system = 1) OR c.owner_id = NEW.owner_id)"
        ") BEGIN SELECT RAISE(ABORT, 'cross-owner category forbidden'); END",
        # v4_classification_rules target_category_id isolation (INSERT & UPDATE)
        "CREATE TRIGGER tr_v4_rules_cat_owner_ins BEFORE INSERT ON v4_classification_rules "
        "WHEN NEW.target_category_id IS NOT NULL AND NOT EXISTS ("
        "SELECT 1 FROM v4_categories c WHERE c.id = NEW.target_category_id AND ((c.owner_id IS NULL AND c.is_system = 1) OR c.owner_id = NEW.owner_id)"
        ") BEGIN SELECT RAISE(ABORT, 'cross-owner category forbidden'); END",
        "CREATE TRIGGER tr_v4_rules_cat_owner_upd BEFORE UPDATE ON v4_classification_rules "
        "WHEN NEW.target_category_id IS NOT NULL AND NOT EXISTS ("
        "SELECT 1 FROM v4_categories c WHERE c.id = NEW.target_category_id AND ((c.owner_id IS NULL AND c.is_system = 1) OR c.owner_id = NEW.owner_id)"
        ") BEGIN SELECT RAISE(ABORT, 'cross-owner category forbidden'); END",
        # v4_holder_memory target_category_id isolation (INSERT & UPDATE)
        "CREATE TRIGGER tr_v4_memory_cat_owner_ins BEFORE INSERT ON v4_holder_memory "
        "WHEN NEW.target_category_id IS NOT NULL AND NOT EXISTS ("
        "SELECT 1 FROM v4_categories c WHERE c.id = NEW.target_category_id AND ((c.owner_id IS NULL AND c.is_system = 1) OR c.owner_id = NEW.owner_id)"
        ") BEGIN SELECT RAISE(ABORT, 'cross-owner category forbidden'); END",
        "CREATE TRIGGER tr_v4_memory_cat_owner_upd BEFORE UPDATE ON v4_holder_memory "
        "WHEN NEW.target_category_id IS NOT NULL AND NOT EXISTS ("
        "SELECT 1 FROM v4_categories c WHERE c.id = NEW.target_category_id AND ((c.owner_id IS NULL AND c.is_system = 1) OR c.owner_id = NEW.owner_id)"
        ") BEGIN SELECT RAISE(ABORT, 'cross-owner category forbidden'); END",
        # v4_external_category_mappings MUST ONLY reference global system categories (INSERT & UPDATE)
        "CREATE TRIGGER tr_v4_ext_cat_map_system_ins BEFORE INSERT ON v4_external_category_mappings "
        "WHEN NEW.canonical_category_id IS NOT NULL AND NOT EXISTS ("
        "SELECT 1 FROM v4_categories c WHERE c.id = NEW.canonical_category_id AND c.owner_id IS NULL AND c.is_system = 1"
        ") BEGIN SELECT RAISE(ABORT, 'external mapping must reference system category'); END",
        "CREATE TRIGGER tr_v4_ext_cat_map_system_upd BEFORE UPDATE ON v4_external_category_mappings "
        "WHEN NEW.canonical_category_id IS NOT NULL AND NOT EXISTS ("
        "SELECT 1 FROM v4_categories c WHERE c.id = NEW.canonical_category_id AND c.owner_id IS NULL AND c.is_system = 1"
        ") BEGIN SELECT RAISE(ABORT, 'external mapping must reference system category'); END",
    )
    for ddl in triggers:
        op.execute(ddl)


def downgrade() -> None:
    for table in (
        "v4_classification_events",
        "v4_transaction_classifications",
        "v4_holder_memory",
        "v4_classification_rules",
        "v4_external_category_mappings",
        "v4_categories",
        "v4_sync_cursors",
        "v4_sync_runs",
        "v4_resource_coverage",
        "v4_investment_observations",
        "v4_transaction_revisions",
        "v4_transactions",
        "v4_account_balances",
        "v4_observations",
        "v4_account_external_links",
        "v4_accounts",
        "v4_connections",
        "v4_owner_authorizations",
        "v4_schema_meta",
        "security_password_attempts",
        "security_events",
        "security_session_versions",
        "users",
    ):
        op.drop_table(table)

"""Enable LIVE_READ transport mode, frozen cursor window, and sanitized investment probes.

Revision ID: v4_002
Revises: v4_001
Create Date: 2027-01-01
"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa

revision = "v4_002"
down_revision = "v4_001"
branch_labels = None
depends_on = None


def _recreate_connections_table(*, allow_live_read: bool) -> None:
    modes = (
        "('SIMULATED', 'LIVE_READ', 'FILE', 'HISTORICAL', 'LIVE_DISABLED')"
        if allow_live_read
        else "('SIMULATED', 'FILE', 'HISTORICAL', 'LIVE_DISABLED')"
    )
    # SQLite 12-step table rebuild: create _new, copy, DROP old, RENAME _new -> target
    # (Never rename the referenced table first, or SQLite 3.26+ rewrites child FKs!)
    op.create_table(
        "_v4_connections_new",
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
            f"transport_mode IN {modes}",
            name="ck_v4_connection_transport_mode",
        ),
    )
    op.execute(
        """
        INSERT INTO _v4_connections_new (
            id, owner_id, provider, external_item_id, institution_name, institution_code,
            connector_kind, transport_mode, authorized_resources_json, consent_state,
            consent_granted_at, consent_expires_at, consent_revoked_at, last_synced_at,
            created_at, updated_at
        )
        SELECT
            id, owner_id, provider, external_item_id, institution_name, institution_code,
            connector_kind, transport_mode, authorized_resources_json, consent_state,
            consent_granted_at, consent_expires_at, consent_revoked_at, last_synced_at,
            created_at, updated_at
        FROM v4_connections
        """
    )
    op.execute("DROP TABLE v4_connections")
    op.execute("ALTER TABLE _v4_connections_new RENAME TO v4_connections")
    op.create_index("ix_v4_connections_owner_provider", "v4_connections", ["owner_id", "provider"])


def _recreate_sync_runs_table(*, allow_live_read: bool) -> None:
    modes = (
        "('SIMULATED', 'LIVE_READ', 'FILE', 'HISTORICAL', 'LIVE_DISABLED')"
        if allow_live_read
        else "('SIMULATED', 'FILE', 'HISTORICAL', 'LIVE_DISABLED')"
    )
    op.create_table(
        "_v4_sync_runs_new",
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
            ["owner_id", "connection_id"],
            ["v4_connections.owner_id", "v4_connections.id"],
            ondelete="RESTRICT",
            name="fk_v4_sync_run_owner_conn",
        ),
        sa.CheckConstraint(
            "status IN ('RUNNING', 'COMPLETED', 'PARTIAL', 'FAILED', 'INTERRUPTED')",
            name="ck_v4_sync_run_status",
        ),
        sa.CheckConstraint(
            f"transport_mode IN {modes}",
            name="ck_v4_sync_run_transport",
        ),
    )
    op.execute(
        """
        INSERT INTO _v4_sync_runs_new (
            id, owner_id, connection_id, provider, transport_mode, status,
            requested_resources_json, pages_completed, records_ingested,
            records_updated, records_replayed, error_code, error_message,
            started_at, completed_at
        )
        SELECT
            id, owner_id, connection_id, provider, transport_mode, status,
            requested_resources_json, pages_completed, records_ingested,
            records_updated, records_replayed, error_code, error_message,
            started_at, completed_at
        FROM v4_sync_runs
        """
    )
    op.execute("DROP TABLE v4_sync_runs")
    op.execute("ALTER TABLE _v4_sync_runs_new RENAME TO v4_sync_runs")
    op.create_index("ix_v4_sync_runs_owner_conn", "v4_sync_runs", ["owner_id", "connection_id", "started_at"])


def upgrade() -> None:
    _recreate_connections_table(allow_live_read=True)
    _recreate_sync_runs_table(allow_live_read=True)

    # Freeze dateFrom window on cursors so cross-day resumption preserves exact Pluggy V2 selectors
    op.add_column("v4_sync_cursors", sa.Column("window_from_date", sa.String(10), nullable=True))

    # Persist sanitized read-only investment coverage probe diagnostics (zero private values/names)
    op.create_table(
        "v4_investment_probes",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("owner_id", sa.String(32), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("connection_id", sa.String(36), nullable=False),
        sa.Column("transport_mode", sa.String(24), nullable=False),
        sa.Column("coverage_verdict", sa.String(64), nullable=False),
        sa.Column("resources_endpoint_state", sa.String(64), nullable=False),
        sa.Column("summary_json", sa.Text(), nullable=False),
        sa.Column("http_calls_used", sa.Integer(), nullable=False),
        sa.Column("probed_at", sa.String(40), nullable=False),
        sa.ForeignKeyConstraint(
            ["owner_id", "connection_id"],
            ["v4_connections.owner_id", "v4_connections.id"],
            ondelete="RESTRICT",
            name="fk_v4_inv_probe_owner_conn",
        ),
        sa.CheckConstraint(
            "transport_mode IN ('SIMULATED', 'LIVE_READ')",
            name="ck_v4_inv_probe_transport",
        ),
    )
    op.create_index("ix_v4_inv_probes_owner_conn", "v4_investment_probes", ["owner_id", "connection_id", "probed_at"])


def downgrade() -> None:
    op.drop_table("v4_investment_probes")
    with op.batch_alter_table("v4_sync_cursors") as batch_op:
        batch_op.drop_column("window_from_date")
    _recreate_sync_runs_table(allow_live_read=False)
    _recreate_connections_table(allow_live_read=False)

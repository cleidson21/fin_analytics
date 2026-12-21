"""Persist owner-scoped deterministic briefing attempts after D7.

The application reserves RUNNING under BEGIN IMMEDIATE and finalizes in a
second transaction. This schema prevents duplicate attempts or overlapping
RUNNING rows, but deliberately does not infer that an old RUNNING row is dead.
"""
import sqlalchemy as sa
from alembic import op

revision = "e4b6a2c9d713"
down_revision = "d7a4b8c2e610"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "deterministic_briefing_runs",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("owner_id", sa.String(32), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("kind", sa.String(24), nullable=False),
        sa.Column("month", sa.String(7), nullable=False),
        sa.Column("reference_date", sa.String(10), nullable=False),
        sa.Column("period_key", sa.String(16), nullable=False),
        sa.Column("idempotency_key", sa.String(128)),
        sa.Column("state", sa.String(12), nullable=False),
        sa.Column("attempt", sa.Integer(), nullable=False),
        sa.Column("started_at", sa.String(40), nullable=False),
        sa.Column("finished_at", sa.String(40)),
        sa.Column("failure_code", sa.String(80)),
        sa.Column("coverage", sa.Text()),
        sa.Column("methodology", sa.String(120)),
        sa.Column("sources_json", sa.Text()),
        sa.Column("limitations_json", sa.Text()),
        sa.Column("briefing_json", sa.Text()),
        sa.CheckConstraint("length(owner_id) = 32 AND owner_id NOT GLOB '*[^0-9a-f]*'",
                           name="ck_briefing_owner_hex"),
        sa.CheckConstraint("kind IN ('DAILY','WEEKLY','MONTHLY','PORTFOLIO','BUDGET','GOALS','MARKET')",
                           name="ck_briefing_kind"),
        sa.CheckConstraint("attempt >= 1", name="ck_briefing_attempt"),
        sa.CheckConstraint("idempotency_key IS NULL OR "
                           "(length(idempotency_key) BETWEEN 1 AND 128 AND trim(idempotency_key) = idempotency_key)",
                           name="ck_briefing_idempotency_key"),
        sa.CheckConstraint("(state = 'RUNNING' AND finished_at IS NULL "
                           "AND failure_code IS NULL AND briefing_json IS NULL) OR "
                           "(state = 'SUCCEEDED' AND finished_at IS NOT NULL "
                           "AND failure_code IS NULL AND briefing_json IS NOT NULL) OR "
                           "(state = 'FAILED' AND finished_at IS NOT NULL "
                           "AND failure_code IS NOT NULL AND briefing_json IS NULL)",
                           name="ck_briefing_state_payload"),
        sa.CheckConstraint("briefing_json IS NULL OR length(briefing_json) <= 262144",
                           name="ck_briefing_snapshot_size"),
        sa.UniqueConstraint("owner_id", "kind", "period_key", "attempt",
                            name="uq_briefing_attempt"),
    )
    op.create_index("ix_briefing_runs_owner_started", "deterministic_briefing_runs",
                    ["owner_id", "started_at"])
    op.create_index("ix_briefing_runs_owner_kind_period", "deterministic_briefing_runs",
                    ["owner_id", "kind", "period_key"])
    op.create_index("ux_briefing_runs_owner_idempotency", "deterministic_briefing_runs",
                    ["owner_id", "idempotency_key"], unique=True,
                    sqlite_where=sa.text("idempotency_key IS NOT NULL"))
    op.create_index("ux_briefing_runs_one_running", "deterministic_briefing_runs",
                    ["owner_id", "kind", "period_key"], unique=True,
                    sqlite_where=sa.text("state = 'RUNNING'"))


def downgrade():
    if op.get_bind().execute(sa.text(
            "SELECT 1 FROM deterministic_briefing_runs LIMIT 1")).first():
        raise RuntimeError("Downgrade would discard briefing snapshots or attempts")
    for name in ("ux_briefing_runs_one_running", "ux_briefing_runs_owner_idempotency",
                 "ix_briefing_runs_owner_kind_period", "ix_briefing_runs_owner_started"):
        op.drop_index(name, table_name="deterministic_briefing_runs")
    op.drop_table("deterministic_briefing_runs")

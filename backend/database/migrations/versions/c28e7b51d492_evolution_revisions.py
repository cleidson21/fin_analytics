"""Append-only owner decisions for changed MyProfit Evolution months.

Prepared for disposable SQLite rehearsal. Operational upgrade needs OPS.
"""
import sqlalchemy as sa
from alembic import op

revision = "c28e7b51d492"
down_revision = "9f3c7d21a6b4"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "portfolio_evolution_revisions",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("owner_id", sa.Uuid(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("actor_id", sa.Uuid(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("account_id", sa.String(160), nullable=False),
        sa.Column("reference_month", sa.String(7), nullable=False),
        sa.Column("revision", sa.Integer(), nullable=False),
        sa.Column("decision", sa.String(24), nullable=False),
        sa.Column("before_json", sa.Text(), nullable=False),
        sa.Column("after_json", sa.Text(), nullable=False),
        sa.Column("previous_run_id", sa.String(36), sa.ForeignKey("sync_logs.id"), nullable=False),
        sa.Column("source_run_id", sa.String(36), sa.ForeignKey("sync_logs.id"), nullable=False),
        sa.Column("previous_sha256", sa.String(64), nullable=True),
        sa.Column("source_sha256", sa.String(64), nullable=False),
        sa.Column("export_scope", sa.String(160), nullable=False),
        sa.Column("presentation_currency", sa.String(3), nullable=False),
        sa.Column("source_line_no", sa.Integer(), nullable=False),
        sa.Column("decision_fingerprint", sa.String(64), nullable=False),
        sa.Column("reason", sa.String(500), nullable=False),
        sa.Column("known_at", sa.String(40), nullable=False),
        sa.CheckConstraint("revision >= 1"),
        sa.CheckConstraint("decision IN ('KEEP_EXISTING','ADMIT_SOURCE')"),
        sa.UniqueConstraint("account_id", "reference_month", "revision"),
        sa.UniqueConstraint("source_run_id", "account_id", "reference_month"),
    )
    op.create_index("ix_evolution_revisions_scope_time", "portfolio_evolution_revisions",
                    ["owner_id", "account_id", "reference_month", "known_at"])
    for action in ("UPDATE", "DELETE"):
        op.execute(f"CREATE TRIGGER evolution_revisions_no_{action.lower()} "
                   f"BEFORE {action} ON portfolio_evolution_revisions "
                   "BEGIN SELECT RAISE(ABORT, 'append only'); END")


def downgrade():
    bind = op.get_bind()
    if bind.execute(sa.text("SELECT 1 FROM portfolio_evolution_revisions LIMIT 1")).first():
        raise RuntimeError("Downgrade would discard evolution revision history")
    for action in ("UPDATE", "DELETE"):
        op.execute(f"DROP TRIGGER evolution_revisions_no_{action.lower()}")
    op.drop_index("ix_evolution_revisions_scope_time", table_name="portfolio_evolution_revisions")
    op.drop_table("portfolio_evolution_revisions")

"""D7 evidence bindings and observed Evolution baseline transitions.

Operational application requires a separate guarded OPS authorization.
"""
import sqlalchemy as sa
from alembic import op

revision = "d7a4b8c2e610"
down_revision = "c28e7b51d492"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "myprofit_evolution_evidence_bindings",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("run_id", sa.String(36), sa.ForeignKey("sync_logs.id"), nullable=False, unique=True),
        sa.Column("owner_id", sa.Uuid(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("actor_id", sa.Uuid(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("account_id", sa.String(160), nullable=False),
        sa.Column("file_sha256", sa.String(64), nullable=False),
        sa.Column("recorded_sha256", sa.String(64)),
        sa.Column("export_scope_declaration", sa.String(160), nullable=False),
        sa.Column("presentation_currency_observed", sa.String(3), nullable=False),
        sa.Column("staging_digest", sa.String(64), nullable=False),
        sa.Column("bound_at", sa.String(40), nullable=False),
    )
    op.create_table(
        "portfolio_evolution_baseline_rows",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("transition_id", sa.String(36), nullable=False),
        sa.Column("owner_id", sa.Uuid(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("actor_id", sa.Uuid(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("account_id", sa.String(160), nullable=False),
        sa.Column("reference_month", sa.String(7), nullable=False),
        sa.Column("previous_run_id", sa.String(36), sa.ForeignKey("sync_logs.id"), nullable=False),
        sa.Column("source_run_id", sa.String(36), sa.ForeignKey("sync_logs.id"), nullable=False),
        sa.Column("source_sha256", sa.String(64), nullable=False),
        sa.Column("export_scope_declaration", sa.String(160), nullable=False),
        sa.Column("presentation_currency_observed", sa.String(3), nullable=False),
        sa.Column("before_json", sa.Text(), nullable=False),
        sa.Column("after_json", sa.Text(), nullable=False),
        sa.Column("effects_digest", sa.String(64), nullable=False),
        sa.Column("reason", sa.String(500), nullable=False),
        sa.Column("known_at", sa.String(40), nullable=False),
        sa.UniqueConstraint("source_run_id", "account_id", "reference_month"),
    )
    op.create_index("ix_evolution_baseline_temporal", "portfolio_evolution_baseline_rows",
                    ["owner_id", "account_id", "reference_month", "known_at"])
    for table in ("myprofit_evolution_evidence_bindings", "portfolio_evolution_baseline_rows"):
        for action in ("UPDATE", "DELETE"):
            op.execute(f"CREATE TRIGGER {table}_no_{action.lower()} BEFORE {action} ON {table} "
                       "BEGIN SELECT RAISE(ABORT, 'append only'); END")


def downgrade():
    bind = op.get_bind()
    for table in ("myprofit_evolution_evidence_bindings", "portfolio_evolution_baseline_rows"):
        if bind.execute(sa.text(f"SELECT 1 FROM {table} LIMIT 1")).first():
            raise RuntimeError("Downgrade would discard D7 evidence or baseline history")
    op.drop_index("ix_evolution_baseline_temporal", table_name="portfolio_evolution_baseline_rows")
    for table in ("portfolio_evolution_baseline_rows", "myprofit_evolution_evidence_bindings"):
        for action in ("UPDATE", "DELETE"):
            op.execute(f"DROP TRIGGER {table}_no_{action.lower()}")
        op.drop_table(table)

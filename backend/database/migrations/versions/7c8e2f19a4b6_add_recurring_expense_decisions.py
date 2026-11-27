"""Owner decisions and append-only audit for governed recurring expenses."""
import sqlalchemy as sa
from alembic import op

revision = "7c8e2f19a4b6"
down_revision = "63e2a147bf90"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "recurring_expense_decisions",
        sa.Column("user_id", sa.Uuid(), sa.ForeignKey("users.id"), primary_key=True),
        sa.Column("candidate_id", sa.String(80), primary_key=True),
        sa.Column("decision", sa.String(16), nullable=False),
        sa.Column("evidence_fingerprint", sa.String(71), nullable=False),
        sa.Column("revision", sa.Integer(), nullable=False),
        sa.Column("display_name", sa.String(255), nullable=False),
        sa.Column("category_provider", sa.String(64), nullable=False),
        sa.Column("category_name", sa.String(255), nullable=False),
        sa.Column("observed_count", sa.Integer(), nullable=False),
        sa.Column("last_occurrence_on", sa.String(10), nullable=False),
        sa.Column("updated_at", sa.String(32), nullable=False),
        sa.CheckConstraint("decision IN ('CONFIRMED','REJECTED','REVIEW')"),
        sa.CheckConstraint("revision >= 1 AND observed_count >= 1"),
    )
    op.create_table(
        "recurring_expense_events",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("user_id", sa.Uuid(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("candidate_id", sa.String(80), nullable=False),
        sa.Column("decision", sa.String(16), nullable=False),
        sa.Column("evidence_fingerprint", sa.String(71), nullable=False),
        sa.Column("revision", sa.Integer(), nullable=False),
        sa.Column("observed_count", sa.Integer(), nullable=False),
        sa.Column("last_occurrence_on", sa.String(10), nullable=False),
        sa.Column("periodicity", sa.String(16), nullable=False),
        sa.Column("money_coverage", sa.String(20), nullable=False),
        sa.Column("observed_total_brl", sa.String(64), nullable=True),
        sa.Column("source_keys_json", sa.Text(), nullable=False),
        sa.Column("changed_at", sa.String(32), nullable=False),
        sa.ForeignKeyConstraint(
            ["user_id", "candidate_id"],
            ["recurring_expense_decisions.user_id", "recurring_expense_decisions.candidate_id"],
        ),
    )
    op.create_index("ix_recurring_expense_events_owner_candidate", "recurring_expense_events",
                    ["user_id", "candidate_id"])
    op.execute("CREATE TRIGGER recurring_expense_events_no_update BEFORE UPDATE ON recurring_expense_events "
               "BEGIN SELECT RAISE(ABORT, 'append only'); END")
    op.execute("CREATE TRIGGER recurring_expense_events_no_delete BEFORE DELETE ON recurring_expense_events "
               "BEGIN SELECT RAISE(ABORT, 'append only'); END")


def downgrade():
    bind = op.get_bind()
    if bind.execute(sa.text("SELECT 1 FROM recurring_expense_events LIMIT 1")).first() or bind.execute(
        sa.text("SELECT 1 FROM recurring_expense_decisions LIMIT 1")
    ).first():
        raise RuntimeError("Downgrade would discard recurring-expense decisions")
    op.drop_index("ix_recurring_expense_events_owner_candidate", table_name="recurring_expense_events")
    op.drop_table("recurring_expense_events")
    op.drop_table("recurring_expense_decisions")

"""Owner-scoped monthly category limits and append-only revisions."""
import sqlalchemy as sa
from alembic import op

revision = "63e2a147bf90"
down_revision = "29ba531c8e74"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "monthly_category_budgets",
        sa.Column("user_id", sa.Uuid(), sa.ForeignKey("users.id"), primary_key=True),
        sa.Column("month", sa.String(7), primary_key=True),
        sa.Column("category_provider", sa.String(), primary_key=True),
        sa.Column("category_name", sa.String(), primary_key=True),
        sa.Column("limit_brl", sa.Text(), nullable=False),
        sa.Column("revision", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(["category_provider", "category_name"], ["categories.provider", "categories.name"]),
        sa.CheckConstraint("length(month)=7 AND substr(month,5,1)='-' AND substr(month,6,2) BETWEEN '01' AND '12'"),
        sa.CheckConstraint("revision >= 1"),
    )
    op.create_table(
        "monthly_budget_events",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("user_id", sa.Uuid(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("month", sa.String(7), nullable=False),
        sa.Column("category_provider", sa.String(), nullable=False),
        sa.Column("category_name", sa.String(), nullable=False),
        sa.Column("revision", sa.Integer(), nullable=False),
        sa.Column("limit_brl", sa.Text(), nullable=False),
        sa.Column("changed_at", sa.String(27), nullable=False),
    )
    op.execute("CREATE TRIGGER monthly_budget_events_no_update BEFORE UPDATE ON monthly_budget_events BEGIN SELECT RAISE(ABORT, 'append only'); END")
    op.execute("CREATE TRIGGER monthly_budget_events_no_delete BEFORE DELETE ON monthly_budget_events BEGIN SELECT RAISE(ABORT, 'append only'); END")


def downgrade():
    bind = op.get_bind()
    if bind.execute(sa.text("SELECT 1 FROM monthly_category_budgets LIMIT 1")).first() or bind.execute(sa.text("SELECT 1 FROM monthly_budget_events LIMIT 1")).first():
        raise RuntimeError("Downgrade would discard budget history")
    op.drop_table("monthly_budget_events")
    op.drop_table("monthly_category_budgets")

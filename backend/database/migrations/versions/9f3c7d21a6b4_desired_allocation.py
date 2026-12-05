"""Owner-scoped desired allocation with immutable revisions; no position valuation."""
import sqlalchemy as sa
from alembic import op

revision = "9f3c7d21a6b4"
down_revision = "5a42c9d1e730"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "desired_allocations",
        sa.Column("user_id", sa.Uuid(), sa.ForeignKey("users.id"), primary_key=True),
        sa.Column("revision", sa.Integer(), nullable=False),
        sa.Column("classes_json", sa.Text(), nullable=False),
        sa.Column("created_at", sa.String(40), nullable=False),
        sa.Column("updated_at", sa.String(40), nullable=False),
        sa.CheckConstraint("revision >= 1"),
    )
    op.create_table(
        "desired_allocation_revisions",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("user_id", sa.Uuid(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("revision", sa.Integer(), nullable=False),
        sa.Column("classes_json", sa.Text(), nullable=False),
        sa.Column("changed_at", sa.String(40), nullable=False),
        sa.UniqueConstraint("user_id", "revision"),
    )
    for action in ("UPDATE", "DELETE"):
        op.execute(f"CREATE TRIGGER desired_allocation_revisions_no_{action.lower()} "
                   f"BEFORE {action} ON desired_allocation_revisions "
                   "BEGIN SELECT RAISE(ABORT, 'append only'); END")


def downgrade():
    bind = op.get_bind()
    for table in ("desired_allocation_revisions", "desired_allocations"):
        if bind.execute(sa.text(f"SELECT 1 FROM {table} LIMIT 1")).first():
            raise RuntimeError("Downgrade would discard desired allocation history")
    op.drop_table("desired_allocation_revisions")
    op.drop_table("desired_allocations")

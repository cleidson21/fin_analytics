"""Add owner-scoped labels for stable category identities."""
import sqlalchemy as sa
from alembic import op

revision = "21b6d8a0e4c9"
down_revision = "7c8e2f19a4b6"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "owned_categories",
        sa.Column("user_id", sa.Uuid(), sa.ForeignKey("users.id"), primary_key=True),
        sa.Column("category_provider", sa.String(32), nullable=False, server_default="finanalytics"),
        sa.Column("category_name", sa.String(40), primary_key=True),
        sa.Column("display_name", sa.String(120), nullable=False),
        sa.Column("normalized_name", sa.String(120), nullable=False),
        sa.Column("archived", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("revision", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(["category_provider", "category_name"],
                                ["categories.provider", "categories.name"], name="fk_owned_category_identity"),
        sa.UniqueConstraint("user_id", "normalized_name", name="uq_owned_category_normalized"),
        sa.CheckConstraint("revision >= 1"),
        sa.CheckConstraint("length(display_name) BETWEEN 1 AND 120"),
        sa.CheckConstraint("category_name LIKE 'own_%'"),
        sa.CheckConstraint("category_provider = 'finanalytics'"),
    )
    op.create_table(
        "owned_category_events",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("user_id", sa.Uuid(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("category_name", sa.String(40), nullable=False),
        sa.Column("action", sa.String(16), nullable=False),
        sa.Column("revision", sa.Integer(), nullable=False),
        sa.Column("display_name", sa.String(120), nullable=False),
        sa.Column("archived", sa.Boolean(), nullable=False),
        sa.Column("changed_at", sa.String(32), nullable=False),
        sa.ForeignKeyConstraint(["user_id", "category_name"],
                                ["owned_categories.user_id", "owned_categories.category_name"]),
        sa.CheckConstraint("action IN ('CREATE','RENAME','ARCHIVE','REACTIVATE')"),
    )
    op.create_index("ix_owned_category_events_identity", "owned_category_events", ["user_id", "category_name"])
    op.execute("CREATE TRIGGER owned_category_events_no_update BEFORE UPDATE ON owned_category_events "
               "BEGIN SELECT RAISE(ABORT, 'append only'); END")
    op.execute("CREATE TRIGGER owned_category_events_no_delete BEFORE DELETE ON owned_category_events "
               "BEGIN SELECT RAISE(ABORT, 'append only'); END")


def downgrade():
    bind = op.get_bind()
    if (bind.execute(sa.text("SELECT 1 FROM owned_category_events LIMIT 1")).first()
            or bind.execute(sa.text("SELECT 1 FROM owned_categories LIMIT 1")).first()):
        raise RuntimeError("Downgrade would discard owned category history")
    op.drop_index("ix_owned_category_events_identity", table_name="owned_category_events")
    op.drop_table("owned_category_events")
    op.drop_table("owned_categories")

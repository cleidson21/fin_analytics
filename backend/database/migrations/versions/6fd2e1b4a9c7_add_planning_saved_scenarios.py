"""Add Planning saved scenarios and short-lived creation receipts."""

import sqlalchemy as sa
from alembic import op

revision = "6fd2e1b4a9c7"
down_revision = "b7e2d1a4c9f3"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "planning_saved_scenarios",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("owner_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("projection", sa.Text(), nullable=False),
        sa.Column("contract_version", sa.Integer(), nullable=False),
        sa.Column("revision", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.String(32), nullable=False),
        sa.Column("updated_at", sa.String(32), nullable=False),
        sa.CheckConstraint("length(name) BETWEEN 1 AND 120", name="ck_planning_saved_name"),
        sa.CheckConstraint("revision >= 1", name="ck_planning_saved_revision"),
        sa.CheckConstraint("contract_version >= 1", name="ck_planning_saved_contract"),
    )
    op.create_index("ix_planning_saved_owner_order", "planning_saved_scenarios", ["owner_id", "updated_at", "id"])
    op.create_table(
        "planning_scenario_creation_receipts",
        sa.Column("owner_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="RESTRICT"), primary_key=True),
        sa.Column("request_key", sa.String(128), primary_key=True),
        sa.Column("scenario_id", sa.Uuid(), nullable=False),
        sa.Column("fingerprint", sa.String(64), nullable=False),
        sa.Column("created_at", sa.String(32), nullable=False),
        sa.Column("expires_at", sa.String(32), nullable=False),
        sa.CheckConstraint("length(request_key) BETWEEN 1 AND 128", name="ck_planning_receipt_key"),
        sa.CheckConstraint("length(fingerprint) = 64", name="ck_planning_receipt_fingerprint"),
        sa.CheckConstraint("expires_at > created_at", name="ck_planning_receipt_expiry"),
    )
    op.create_index("ix_planning_receipt_expiry", "planning_scenario_creation_receipts", ["expires_at"])


def downgrade() -> None:
    op.drop_table("planning_scenario_creation_receipts")
    op.drop_table("planning_saved_scenarios")

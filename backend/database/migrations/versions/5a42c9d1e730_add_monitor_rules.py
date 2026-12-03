"""Owner-scoped manual Monitor V1 rules, immutable revisions and occurrences."""
import sqlalchemy as sa
from alembic import op

revision = "5a42c9d1e730"
down_revision = "21b6d8a0e4c9"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "monitor_rules",
        sa.Column("id", sa.String(32), primary_key=True),
        sa.Column("user_id", sa.Uuid(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("kind", sa.String(24), nullable=False),
        sa.Column("entity_key", sa.String(100), nullable=False),
        sa.Column("operator", sa.String(2), nullable=False),
        sa.Column("threshold", sa.String(64), nullable=False),
        sa.Column("unit", sa.String(32), nullable=False),
        sa.Column("currency", sa.String(8)),
        sa.Column("state", sa.String(16), nullable=False),
        sa.Column("revision", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.String(32), nullable=False),
        sa.Column("updated_at", sa.String(32), nullable=False),
        sa.UniqueConstraint("id", "user_id"),
        sa.CheckConstraint("kind IN ('ASSET_PRICE','MACRO','RSI14','BUDGET_PERCENT')"),
        sa.CheckConstraint("operator IN ('GT','LT')"),
        sa.CheckConstraint("state IN ('ENABLED','DISABLED','ARCHIVED')"),
        sa.CheckConstraint("revision >= 1"),
    )
    op.create_index("ix_monitor_rules_owner", "monitor_rules", ["user_id", "state"])
    op.create_table(
        "monitor_rule_events",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("rule_id", sa.String(32), nullable=False),
        sa.Column("user_id", sa.Uuid(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("revision", sa.Integer(), nullable=False),
        sa.Column("action", sa.String(16), nullable=False),
        sa.Column("snapshot_json", sa.Text(), nullable=False),
        sa.Column("changed_at", sa.String(32), nullable=False),
        sa.ForeignKeyConstraint(["rule_id", "user_id"], ["monitor_rules.id", "monitor_rules.user_id"]),
        sa.UniqueConstraint("rule_id", "revision"),
    )
    op.create_table(
        "monitor_occurrences",
        sa.Column("id", sa.String(32), primary_key=True),
        sa.Column("rule_id", sa.String(32), nullable=False),
        sa.Column("user_id", sa.Uuid(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("rule_revision", sa.Integer(), nullable=False),
        sa.Column("evidence_key", sa.String(160), nullable=False),
        sa.Column("fact_json", sa.Text(), nullable=False),
        sa.Column("observed_at", sa.String(32), nullable=False),
        sa.Column("acknowledged_at", sa.String(32)),
        sa.ForeignKeyConstraint(["rule_id", "user_id"], ["monitor_rules.id", "monitor_rules.user_id"]),
        sa.UniqueConstraint("id", "user_id"),
        sa.UniqueConstraint("rule_id", "rule_revision", "evidence_key"),
    )
    op.create_index("ix_monitor_occurrences_owner", "monitor_occurrences", ["user_id", "rule_id"])
    op.create_table(
        "monitor_ack_events",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("occurrence_id", sa.String(32), nullable=False),
        sa.Column("user_id", sa.Uuid(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("acknowledged_at", sa.String(32), nullable=False),
        sa.ForeignKeyConstraint(["occurrence_id", "user_id"],
                                ["monitor_occurrences.id", "monitor_occurrences.user_id"]),
        sa.UniqueConstraint("occurrence_id"),
    )
    for table in ("monitor_rule_events", "monitor_ack_events"):
        op.execute(f"CREATE TRIGGER {table}_no_update BEFORE UPDATE ON {table} "
                   "BEGIN SELECT RAISE(ABORT, 'append only'); END")
        op.execute(f"CREATE TRIGGER {table}_no_delete BEFORE DELETE ON {table} "
                   "BEGIN SELECT RAISE(ABORT, 'append only'); END")


def downgrade():
    bind = op.get_bind()
    for table in ("monitor_rule_events", "monitor_ack_events", "monitor_occurrences", "monitor_rules"):
        if bind.execute(sa.text(f"SELECT 1 FROM {table} LIMIT 1")).first():
            raise RuntimeError("Downgrade would discard Monitor history")
    op.drop_table("monitor_ack_events")
    op.drop_index("ix_monitor_occurrences_owner", table_name="monitor_occurrences")
    op.drop_table("monitor_occurrences")
    op.drop_table("monitor_rule_events")
    op.drop_index("ix_monitor_rules_owner", table_name="monitor_rules")
    op.drop_table("monitor_rules")

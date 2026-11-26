"""Introduce the owner-scoped, append-only patrimonial register."""
import sqlalchemy as sa
from alembic import op

revision = "73c9a2f1e6b4"
down_revision = "a8c42e0f135d"
branch_labels = None
depends_on = None
TABLES = ("patrimonial_subjects", "patrimonial_observations", "patrimonial_coverage")


def upgrade():
    op.create_table(
        TABLES[0],
        sa.Column("owner_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="RESTRICT"), primary_key=True),
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("kind", sa.String(12), nullable=False),
        sa.Column("label", sa.String(100), nullable=False),
        sa.Column("label_key", sa.String(100), nullable=False),
        sa.Column("account_provider", sa.String()),
        sa.Column("account_external_id", sa.String()),
        sa.Column("starts_on", sa.Date(), nullable=False),
        sa.Column("recorded_at", sa.String(32), nullable=False),
        sa.ForeignKeyConstraint(
            ["account_provider", "account_external_id"], ["accounts.provider", "accounts.external_id"],
            ondelete="RESTRICT", name="fk_patrimonial_subject_account",
        ),
        sa.UniqueConstraint("owner_id", "account_provider", "account_external_id", name="uq_patrimonial_account"),
        sa.UniqueConstraint("owner_id", "kind", "label_key", name="uq_patrimonial_subject_label"),
        sa.CheckConstraint("kind IN ('CASH','INVESTMENT','LIABILITY')", name="ck_patrimonial_kind"),
        sa.CheckConstraint("length(trim(label)) BETWEEN 1 AND 100", name="ck_patrimonial_label"),
        sa.CheckConstraint("(account_provider IS NULL) = (account_external_id IS NULL)", name="ck_patrimonial_account_pair"),
    )
    op.create_table(
        TABLES[1],
        sa.Column("owner_id", sa.Uuid(), primary_key=True),
        sa.Column("subject_id", sa.Uuid(), primary_key=True),
        sa.Column("reference_date", sa.Date(), primary_key=True),
        sa.Column("revision", sa.Integer(), primary_key=True),
        sa.Column("minor_units", sa.BigInteger()),
        sa.Column("currency", sa.String(3)),
        sa.Column("reconciliation", sa.String(16)),
        sa.Column("portfolio_scope", sa.String()),
        sa.Column("evidence_reference", sa.String(80)),
        sa.Column("recorded_at", sa.String(32), nullable=False),
        sa.ForeignKeyConstraint(
            ["owner_id", "subject_id"], ["patrimonial_subjects.owner_id", "patrimonial_subjects.id"],
            ondelete="RESTRICT", name="fk_patrimonial_observation_subject",
        ),
        sa.CheckConstraint("revision >= 1", name="ck_patrimonial_observation_revision"),
        sa.CheckConstraint(
            "(minor_units IS NULL AND currency IS NULL AND reconciliation IS NULL AND portfolio_scope IS NULL) OR "
            "(typeof(minor_units) = 'integer' AND minor_units BETWEEN 0 AND 99999999999999 "
            "AND currency IS NOT NULL AND currency GLOB '[A-Z][A-Z][A-Z]' "
            "AND reconciliation IS NOT NULL AND reconciliation IN ('UNKNOWN','OUTSIDE','INCLUDED','LIABILITY') "
            "AND (portfolio_scope IS NOT NULL) = (reconciliation IN ('OUTSIDE','INCLUDED')))",
            name="ck_patrimonial_observation_value",
        ),
    )
    op.create_index("ix_patrimonial_observation_date", TABLES[1], ["owner_id", "reference_date"])
    op.create_table(
        TABLES[2],
        sa.Column("owner_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="RESTRICT"), primary_key=True),
        sa.Column("reference_date", sa.Date(), primary_key=True),
        sa.Column("revision", sa.Integer(), primary_key=True),
        sa.Column("asset_fingerprint", sa.String(64)),
        sa.Column("liability_fingerprint", sa.String(64)),
        sa.Column("portfolio_evidence_reference", sa.String(80)),
        sa.Column("recorded_at", sa.String(32), nullable=False),
        sa.CheckConstraint("revision >= 1", name="ck_patrimonial_coverage_revision"),
        sa.CheckConstraint(
            "(asset_fingerprint IS NULL) = (portfolio_evidence_reference IS NULL)",
            name="ck_patrimonial_coverage_evidence",
        ),
    )
    for table in TABLES:
        for action in ("UPDATE", "DELETE"):
            op.execute(
                f"CREATE TRIGGER {table}_no_{action.lower()} BEFORE {action} ON {table} "
                "BEGIN SELECT RAISE(ABORT, 'patrimonial history is append-only'); END"
            )


def downgrade():
    bind = op.get_bind()
    for table in TABLES:
        if bind.execute(sa.text(f"SELECT 1 FROM {table} LIMIT 1")).first():
            raise RuntimeError("Restore the pre-migration backup only if no legitimate later writes exist")
    for table in reversed(TABLES):
        op.drop_table(table)

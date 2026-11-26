"""Store completed SGS range evidence and keep the FX version used by attestations."""
import sqlalchemy as sa
from alembic import op

revision = "8f6fa1b2c49e"
down_revision = "73c9a2f1e6b4"
branch_labels = None
depends_on = None
TABLE = "patrimonial_fx_acquisitions"


def upgrade():
    op.create_table(
        TABLE,
        sa.Column("acquisition_id", sa.Text(), primary_key=True),
        sa.Column("coverage_start", sa.Text(), nullable=False),
        sa.Column("coverage_end", sa.Text(), nullable=False),
        sa.Column("proven_through", sa.Text()),
        sa.Column("outcome", sa.Text(), nullable=False),
        sa.Column("known_from", sa.Text(), nullable=False),
        sa.CheckConstraint("coverage_start >= '1994-07-01' AND coverage_end >= coverage_start"),
        sa.CheckConstraint("length(coverage_start)=10 AND length(coverage_end)=10 AND length(known_from)=27"),
        sa.CheckConstraint("outcome IN ('SUCCESS','EMPTY','PARTIAL','FAILED')"),
        sa.CheckConstraint(
            "proven_through IS NULL OR (outcome IN ('SUCCESS','EMPTY') "
            "AND length(proven_through)=10 AND proven_through BETWEEN coverage_start AND coverage_end)"
        ),
    )
    for action in ("UPDATE", "DELETE"):
        op.execute(
            f"CREATE TRIGGER {TABLE}_no_{action.lower()} BEFORE {action} ON {TABLE} "
            "BEGIN SELECT RAISE(ABORT, 'patrimonial FX evidence is append-only'); END"
        )
    op.add_column("patrimonial_coverage", sa.Column("fx_evidence_json", sa.Text()))


def downgrade():
    bind = op.get_bind()
    if bind.execute(sa.text(f"SELECT 1 FROM {TABLE} LIMIT 1")).first() or bind.execute(sa.text(
        "SELECT 1 FROM patrimonial_coverage WHERE fx_evidence_json IS NOT NULL LIMIT 1"
    )).first():
        raise RuntimeError("Downgrade would discard historical FX evidence")
    op.drop_column("patrimonial_coverage", "fx_evidence_json")
    op.drop_table(TABLE)

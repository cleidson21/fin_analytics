"""Persist per-user session version and minimal password-change audit."""
import sqlalchemy as sa
from alembic import op

revision = "29ba531c8e74"
down_revision = "4da15f80c7e2"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "security_session_versions",
        sa.Column("user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("version", sa.Integer(), nullable=False, server_default="0"),
        sa.CheckConstraint("version >= 0", name="ck_security_version_nonnegative"),
    )
    op.create_table(
        "security_events",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("event", sa.String(32), nullable=False),
        sa.Column("occurred_at", sa.String(27), nullable=False),
        sa.CheckConstraint("event = 'PASSWORD_CHANGED'", name="ck_security_event"),
    )
    op.create_table(
        "security_password_attempts",
        sa.Column("user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("attempts", sa.Integer(), nullable=False),
        sa.Column("window_started_at", sa.Integer(), nullable=False),
    )
    op.execute("CREATE TRIGGER security_events_no_update BEFORE UPDATE ON security_events BEGIN SELECT RAISE(ABORT, 'append only'); END")
    op.execute("CREATE TRIGGER security_events_no_delete BEFORE DELETE ON security_events BEGIN SELECT RAISE(ABORT, 'append only'); END")


def downgrade():
    bind = op.get_bind()
    if bind.execute(sa.text("SELECT 1 FROM security_events LIMIT 1")).first() or bind.execute(
        sa.text("SELECT 1 FROM security_session_versions WHERE version > 0 LIMIT 1")
    ).first():
        raise RuntimeError("Downgrade would discard session revocation evidence")
    op.drop_table("security_events")
    op.drop_table("security_password_attempts")
    op.drop_table("security_session_versions")

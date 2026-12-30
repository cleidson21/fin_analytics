"""Data Hub governed staging, revocable links, decisions and observed facts (canonical-ledger compatible).

Linear successor of `e4b6a2c9d713`. This revision was NEVER published (untracked in Git) nor applied
to any operational database; the first draft assumed an `accounts.id`/`transactions.id` ledger that
does not exist in the official chain and was therefore replaced in place (same revision id, no
dependent revision, no applied copy). It is purely additive:

- no existing table is altered, no row of `accounts`/`transactions` is read or written;
- canonical accounts are referenced by the Pierre composite key `(provider, external_id)`;
- admitted facts go to `data_hub_observed_entries`, never to the certified Pierre ledger;
- staging, decisions and observed facts are append-only, enforced by SQLite triggers.

Fail-closed: refuses to run if the active ledger is not the composite Pierre shape or if any
Data Hub table of an earlier draft already exists.
"""
import sqlalchemy as sa
from alembic import op

revision = "f2c8d4a1b905"
down_revision = "e4b6a2c9d713"
branch_labels = None
depends_on = None

_DATA_HUB_TABLES = (
    "data_hub_account_links",
    "data_hub_staging_runs",
    "data_hub_staged_entries",
    "data_hub_decision_events",
    "data_hub_observed_entries",
)
_LEGACY_DRAFT_TABLES = ("data_hub_confirmation_evidence",)
_OWNER_HEX_CHECK = "length(owner_id) = 32 AND owner_id NOT GLOB '*[^0-9a-f]*'"


def _columns(inspector, table):
    return {column["name"] for column in inspector.get_columns(table)}


def _require_composite_pierre_ledger():
    inspector = sa.inspect(op.get_bind())
    for table in ("users", "accounts", "transactions"):
        if not inspector.has_table(table):
            raise RuntimeError("Data Hub requires the canonical ledger tables")
    if "id" not in _columns(inspector, "users"):
        raise RuntimeError("Data Hub requires users.id")
    accounts = _columns(inspector, "accounts")
    transactions = _columns(inspector, "transactions")
    if "id" in accounts or "id" in transactions:
        raise RuntimeError("Data Hub does not support a surrogate-id ledger")
    if not {"provider", "external_id", "name", "type"} <= accounts:
        raise RuntimeError("Data Hub requires the composite Pierre accounts identity")
    if not {
        "provider", "external_id", "account_provider", "account_external_id",
        "amount", "currency", "date", "status", "type", "description",
    } <= transactions:
        raise RuntimeError("Data Hub requires the composite Pierre transactions identity")
    pk = inspector.get_pk_constraint("accounts").get("constrained_columns") or []
    if sorted(pk) != ["external_id", "provider"]:
        raise RuntimeError("Data Hub requires accounts PRIMARY KEY (provider, external_id)")
    existing = [t for t in _DATA_HUB_TABLES + _LEGACY_DRAFT_TABLES if inspector.has_table(t)]
    if existing:
        raise RuntimeError("Data Hub tables of an earlier draft already exist; refusing to overlay them")


def _append_only(table, *, update=True, delete=True):
    if update:
        op.execute(
            f"CREATE TRIGGER trg_{table}_no_update BEFORE UPDATE ON {table} "
            "BEGIN SELECT RAISE(ABORT, 'DATA_HUB_APPEND_ONLY'); END"
        )
    if delete:
        op.execute(
            f"CREATE TRIGGER trg_{table}_no_delete BEFORE DELETE ON {table} "
            "BEGIN SELECT RAISE(ABORT, 'DATA_HUB_APPEND_ONLY'); END"
        )


def upgrade():
    _require_composite_pierre_ledger()

    op.create_table(
        "data_hub_account_links",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("owner_id", sa.String(32), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("installation_id", sa.String(64), nullable=False),
        sa.Column("canonical_ref_kind", sa.String(24), nullable=False, server_default="PIERRE_ACCOUNT"),
        sa.Column("canonical_provider", sa.String(), nullable=False),
        sa.Column("canonical_external_id", sa.String(), nullable=False),
        sa.Column("source_namespace", sa.String(24), nullable=False),
        sa.Column("institution_code", sa.String(96), nullable=False),
        sa.Column("external_account_id", sa.String(96), nullable=False),
        sa.Column("currency_code", sa.String(3), nullable=False),
        sa.Column("capabilities_json", sa.Text(), nullable=False),
        sa.Column("ownership_evidence_kind", sa.String(48), nullable=False),
        sa.Column("ownership_evidence_note", sa.String(240)),
        sa.Column("revision", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("valid_until", sa.String(40), nullable=False),
        sa.Column("state", sa.String(16), nullable=False, server_default="ACTIVE"),
        sa.Column("revoked_at", sa.String(40)),
        sa.Column("revocation_reason", sa.String(240)),
        sa.Column("created_at", sa.String(40), nullable=False),
        sa.Column("updated_at", sa.String(40), nullable=False),
        sa.ForeignKeyConstraint(
            ["canonical_provider", "canonical_external_id"],
            ["accounts.provider", "accounts.external_id"],
            name="fk_dh_link_canonical_account",
            onupdate="RESTRICT",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(_OWNER_HEX_CHECK, name="ck_dh_link_owner_hex"),
        sa.CheckConstraint("canonical_ref_kind = 'PIERRE_ACCOUNT'", name="ck_dh_link_ref_kind"),
        sa.CheckConstraint("canonical_provider IN ('pierre','PIERRE')", name="ck_dh_link_pierre_namespace"),
        sa.CheckConstraint("state IN ('ACTIVE','REVOKED')", name="ck_dh_link_state"),
        sa.CheckConstraint("revision >= 1", name="ck_dh_link_revision"),
        sa.CheckConstraint(
            "(state = 'ACTIVE' AND revoked_at IS NULL) OR (state = 'REVOKED' AND revoked_at IS NOT NULL)",
            name="ck_dh_link_revocation",
        ),
    )
    op.create_index(
        "ux_dh_account_links_active_external",
        "data_hub_account_links",
        ["owner_id", "source_namespace", "institution_code", "external_account_id"],
        unique=True,
        sqlite_where=sa.text("state = 'ACTIVE'"),
    )
    op.create_index("ix_dh_account_links_owner_state", "data_hub_account_links", ["owner_id", "state"])
    op.execute(
        "CREATE TRIGGER trg_data_hub_account_links_no_delete BEFORE DELETE ON data_hub_account_links "
        "BEGIN SELECT RAISE(ABORT, 'DATA_HUB_APPEND_ONLY'); END"
    )
    op.execute(
        "CREATE TRIGGER trg_data_hub_account_links_revoked_final BEFORE UPDATE ON data_hub_account_links "
        "WHEN OLD.state = 'REVOKED' BEGIN SELECT RAISE(ABORT, 'DATA_HUB_REVOKED_LINK_IMMUTABLE'); END"
    )
    op.execute(
        "CREATE TRIGGER trg_data_hub_account_links_identity_fixed BEFORE UPDATE ON data_hub_account_links "
        "WHEN NEW.owner_id IS NOT OLD.owner_id OR NEW.canonical_provider IS NOT OLD.canonical_provider "
        "OR NEW.canonical_external_id IS NOT OLD.canonical_external_id "
        "OR NEW.source_namespace IS NOT OLD.source_namespace "
        "OR NEW.institution_code IS NOT OLD.institution_code "
        "OR NEW.external_account_id IS NOT OLD.external_account_id "
        "OR NEW.currency_code IS NOT OLD.currency_code "
        "BEGIN SELECT RAISE(ABORT, 'DATA_HUB_LINK_IDENTITY_IMMUTABLE'); END"
    )

    op.create_table(
        "data_hub_staging_runs",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("owner_id", sa.String(32), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("account_link_id", sa.String(36), sa.ForeignKey("data_hub_account_links.id")),
        sa.Column("account_link_revision", sa.Integer()),
        sa.Column("canonical_provider", sa.String()),
        sa.Column("canonical_external_id", sa.String()),
        sa.Column("file_format", sa.String(24), nullable=False),
        sa.Column("source_namespace", sa.String(24), nullable=False),
        sa.Column("parser_id", sa.String(64), nullable=False),
        sa.Column("parser_version", sa.String(96), nullable=False),
        sa.Column("layout_id", sa.String(96)),
        sa.Column("encoding_used", sa.String(24), nullable=False),
        sa.Column("document_sha256", sa.String(64), nullable=False),
        sa.Column("byte_size", sa.Integer(), nullable=False),
        sa.Column("institution_code", sa.String(96), nullable=False),
        sa.Column("external_account_id", sa.String(96), nullable=False),
        sa.Column("declared_currency", sa.String(3), nullable=False),
        sa.Column("scope_json", sa.Text(), nullable=False),
        sa.Column("authorization_snapshot_json", sa.Text(), nullable=False),
        sa.Column("coverage_notes_json", sa.Text(), nullable=False),
        sa.Column("invalid_rows_json", sa.Text(), nullable=False),
        sa.Column("total_rows_seen", sa.Integer(), nullable=False),
        sa.Column("valid_rows_parsed", sa.Integer(), nullable=False),
        sa.Column("invalid_rows_count", sa.Integer(), nullable=False),
        sa.Column("formula_warnings_count", sa.Integer(), nullable=False),
        sa.Column("state", sa.String(24), nullable=False, server_default="STAGED"),
        sa.Column("revision", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("confirmed_at", sa.String(40)),
        sa.Column("confirmed_preview_digest", sa.String(64)),
        sa.Column("confirmation_idempotency_key", sa.String(128)),
        sa.Column("confirmation_result_json", sa.Text()),
        sa.Column("created_at", sa.String(40), nullable=False),
        sa.Column("updated_at", sa.String(40), nullable=False),
        sa.ForeignKeyConstraint(
            ["canonical_provider", "canonical_external_id"],
            ["accounts.provider", "accounts.external_id"],
            name="fk_dh_run_canonical_account",
            onupdate="RESTRICT",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(_OWNER_HEX_CHECK, name="ck_dh_run_owner_hex"),
        sa.CheckConstraint(
            "(canonical_provider IS NULL) = (canonical_external_id IS NULL)", name="ck_dh_run_account_pair"
        ),
        sa.CheckConstraint("state IN ('STAGED','CONFIRMED','CANCELLED')", name="ck_dh_run_state"),
        sa.CheckConstraint("revision >= 1", name="ck_dh_run_revision"),
    )
    op.create_index(
        "ux_dh_staging_runs_owner_idempotency",
        "data_hub_staging_runs",
        ["owner_id", "confirmation_idempotency_key"],
        unique=True,
        sqlite_where=sa.text("confirmation_idempotency_key IS NOT NULL"),
    )
    op.create_index("ix_dh_staging_runs_owner_created", "data_hub_staging_runs", ["owner_id", "created_at"])
    op.execute(
        "CREATE TRIGGER trg_data_hub_staging_runs_no_delete BEFORE DELETE ON data_hub_staging_runs "
        "BEGIN SELECT RAISE(ABORT, 'DATA_HUB_APPEND_ONLY'); END"
    )
    op.execute(
        "CREATE TRIGGER trg_data_hub_staging_runs_final BEFORE UPDATE ON data_hub_staging_runs "
        "WHEN OLD.state IN ('CONFIRMED','CANCELLED') "
        "BEGIN SELECT RAISE(ABORT, 'DATA_HUB_RUN_FINAL'); END"
    )
    op.execute(
        "CREATE TRIGGER trg_data_hub_staging_runs_document_fixed BEFORE UPDATE ON data_hub_staging_runs "
        "WHEN NEW.owner_id IS NOT OLD.owner_id OR NEW.document_sha256 IS NOT OLD.document_sha256 "
        "OR NEW.account_link_id IS NOT OLD.account_link_id "
        "OR NEW.canonical_provider IS NOT OLD.canonical_provider "
        "OR NEW.canonical_external_id IS NOT OLD.canonical_external_id "
        "OR NEW.institution_code IS NOT OLD.institution_code "
        "OR NEW.external_account_id IS NOT OLD.external_account_id "
        "OR NEW.declared_currency IS NOT OLD.declared_currency "
        "BEGIN SELECT RAISE(ABORT, 'DATA_HUB_RUN_IDENTITY_IMMUTABLE'); END"
    )

    op.create_table(
        "data_hub_staged_entries",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("run_id", sa.String(36), sa.ForeignKey("data_hub_staging_runs.id"), nullable=False),
        sa.Column("row_number", sa.Integer(), nullable=False),
        sa.Column("row_fingerprint", sa.String(64), nullable=False),
        sa.Column("source_namespace", sa.String(24), nullable=False),
        sa.Column("institution_code", sa.String(96), nullable=False),
        sa.Column("external_account_id", sa.String(96), nullable=False),
        sa.Column("external_account_type", sa.String(32)),
        sa.Column("fitid", sa.String(255)),
        sa.Column("effective_date", sa.String(10), nullable=False),
        sa.Column("competence_month", sa.String(7), nullable=False),
        sa.Column("currency", sa.String(3), nullable=False),
        sa.Column("entry_type", sa.String(32), nullable=False),
        sa.Column("amount_decimal_text", sa.String(48), nullable=False),
        sa.Column("description", sa.String(240), nullable=False),
        sa.Column("formula_injection_flagged", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("provenance_json", sa.Text(), nullable=False),
        sa.UniqueConstraint("run_id", "row_number", name="uq_dh_staged_entry_run_row"),
        sa.UniqueConstraint("run_id", "row_fingerprint", name="uq_dh_staged_entry_run_fp"),
    )
    op.create_index("ix_dh_staged_entries_run_id", "data_hub_staged_entries", ["run_id"])
    _append_only("data_hub_staged_entries")

    op.create_table(
        "data_hub_decision_events",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("run_id", sa.String(36), sa.ForeignKey("data_hub_staging_runs.id"), nullable=False),
        sa.Column("owner_id", sa.String(32), nullable=False),
        sa.Column("run_revision", sa.Integer(), nullable=False),
        sa.Column("preview_digest", sa.String(64), nullable=False),
        sa.Column("row_fingerprint", sa.String(64), nullable=False),
        sa.Column("row_number", sa.Integer(), nullable=False),
        sa.Column("effect_at_decision", sa.String(32), nullable=False),
        sa.Column("action", sa.String(24), nullable=False),
        sa.Column("reason", sa.String(240), nullable=False),
        sa.Column("actor_id", sa.String(32), nullable=False),
        sa.Column("decided_at", sa.String(40), nullable=False),
        sa.CheckConstraint(_OWNER_HEX_CHECK, name="ck_dh_decision_owner_hex"),
        sa.CheckConstraint("action IN ('ADMIT_NEW','SKIP_SOURCE','KEEP_EXISTING')", name="ck_dh_decision_action"),
    )
    op.create_index("ix_dh_decision_events_run_fp", "data_hub_decision_events", ["run_id", "row_fingerprint"])
    _append_only("data_hub_decision_events")

    op.create_table(
        "data_hub_observed_entries",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("owner_id", sa.String(32), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("run_id", sa.String(36), sa.ForeignKey("data_hub_staging_runs.id"), nullable=False),
        sa.Column("staged_entry_id", sa.String(36), sa.ForeignKey("data_hub_staged_entries.id"), nullable=False),
        sa.Column("account_link_id", sa.String(36), sa.ForeignKey("data_hub_account_links.id"), nullable=False),
        sa.Column("canonical_ref_kind", sa.String(24), nullable=False, server_default="PIERRE_ACCOUNT"),
        sa.Column("canonical_provider", sa.String(), nullable=False),
        sa.Column("canonical_external_id", sa.String(), nullable=False),
        sa.Column("source_namespace", sa.String(24), nullable=False),
        sa.Column("institution_code", sa.String(96), nullable=False),
        sa.Column("external_account_id", sa.String(96), nullable=False),
        sa.Column("fitid", sa.String(255)),
        sa.Column("row_fingerprint", sa.String(64), nullable=False),
        sa.Column("entry_type", sa.String(32), nullable=False),
        sa.Column("amount_decimal_text", sa.String(48), nullable=False),
        sa.Column("currency", sa.String(3), nullable=False),
        sa.Column("effective_date", sa.String(10), nullable=False),
        sa.Column("competence_month", sa.String(7), nullable=False),
        sa.Column("description", sa.String(240), nullable=False),
        sa.Column("matched_reference", sa.String(160)),
        sa.Column("decision_id", sa.String(36)),
        sa.Column("document_sha256", sa.String(64), nullable=False),
        sa.Column("parser_id", sa.String(64), nullable=False),
        sa.Column("parser_version", sa.String(96), nullable=False),
        sa.Column("preview_digest", sa.String(64), nullable=False),
        sa.Column("idempotency_key", sa.String(128), nullable=False),
        sa.Column("admitted_at", sa.String(40), nullable=False),
        sa.ForeignKeyConstraint(
            ["canonical_provider", "canonical_external_id"],
            ["accounts.provider", "accounts.external_id"],
            name="fk_dh_observed_canonical_account",
            onupdate="RESTRICT",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(_OWNER_HEX_CHECK, name="ck_dh_observed_owner_hex"),
        sa.CheckConstraint("canonical_ref_kind = 'PIERRE_ACCOUNT'", name="ck_dh_observed_ref_kind"),
        sa.CheckConstraint("source_namespace NOT IN ('PIERRE','pierre')", name="ck_dh_observed_not_pierre"),
        sa.CheckConstraint("length(currency) = 3", name="ck_dh_observed_currency"),
        sa.UniqueConstraint("run_id", "row_fingerprint", name="uq_dh_observed_run_fp"),
    )
    op.create_index(
        "ux_dh_observed_composite_fitid",
        "data_hub_observed_entries",
        ["owner_id", "source_namespace", "institution_code", "external_account_id", "fitid"],
        unique=True,
        sqlite_where=sa.text("fitid IS NOT NULL"),
    )
    op.create_index(
        "ix_dh_observed_owner_account_date",
        "data_hub_observed_entries",
        ["owner_id", "canonical_provider", "canonical_external_id", "effective_date"],
    )
    _append_only("data_hub_observed_entries")


def downgrade():
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    for table in _DATA_HUB_TABLES:
        if inspector.has_table(table) and bind.execute(sa.text(f"SELECT 1 FROM {table} LIMIT 1")).first():
            raise RuntimeError(f"Downgrade would discard persisted Data Hub records in {table}")

    for table in (
        "data_hub_observed_entries",
        "data_hub_decision_events",
        "data_hub_staged_entries",
    ):
        op.execute(f"DROP TRIGGER IF EXISTS trg_{table}_no_update")
        op.execute(f"DROP TRIGGER IF EXISTS trg_{table}_no_delete")
    for trigger in (
        "trg_data_hub_staging_runs_no_delete",
        "trg_data_hub_staging_runs_final",
        "trg_data_hub_staging_runs_document_fixed",
        "trg_data_hub_account_links_no_delete",
        "trg_data_hub_account_links_revoked_final",
        "trg_data_hub_account_links_identity_fixed",
    ):
        op.execute(f"DROP TRIGGER IF EXISTS {trigger}")

    op.drop_index("ix_dh_observed_owner_account_date", table_name="data_hub_observed_entries")
    op.drop_index("ux_dh_observed_composite_fitid", table_name="data_hub_observed_entries")
    op.drop_table("data_hub_observed_entries")

    op.drop_index("ix_dh_decision_events_run_fp", table_name="data_hub_decision_events")
    op.drop_table("data_hub_decision_events")

    op.drop_index("ix_dh_staged_entries_run_id", table_name="data_hub_staged_entries")
    op.drop_table("data_hub_staged_entries")

    op.drop_index("ix_dh_staging_runs_owner_created", table_name="data_hub_staging_runs")
    op.drop_index("ux_dh_staging_runs_owner_idempotency", table_name="data_hub_staging_runs")
    op.drop_table("data_hub_staging_runs")

    op.drop_index("ix_dh_account_links_owner_state", table_name="data_hub_account_links")
    op.drop_index("ux_dh_account_links_active_external", table_name="data_hub_account_links")
    op.drop_table("data_hub_account_links")

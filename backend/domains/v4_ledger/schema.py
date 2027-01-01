"""Clean Alembic-driven V4 SQLite initialization and strict fail-closed V3/V4 boundary guard (V4-01.2).

Invariants:
- NEVER uses `create_all` as the schema evolution strategy: runs the dedicated Alembic
  migration chain (`backend/domains/v4_ledger/migrations/`, version_table=`v4_alembic_version`,
  head=`v4_001`).
- Explicitly loads `UserModel` via `models.py` so standalone fresh-process bootstrap NEVER
  depends on FastAPI import ordering.
- `assert_not_v3_database()` verifies ALL structural protections:
  1. Exact Alembic revision `v4_001` in `v4_alembic_version`;
  2. Complete `V4_REQUIRED_TABLES` set and ZERO non-V4 / legacy / unknown tables;
  3. Authentic `v4_schema_meta` marker (`baseline_kind = 'V4_CLEAN_NEUTRAL'`);
  4. Essential composite `(owner_id, ...)` foreign keys via SQLite `PRAGMA foreign_key_list`;
  5. Essential identity indexes (`ux_v4_tx_canonical_source_identity`, `ux_v4_active_external_account`,
     `uq_v4_obs_idempotency` covering `connection_id`);
  6. ALL mandatory SQLite triggers (append-only RAW/revisions/events + cross-owner taxonomy INSERT/UPDATE).
"""
from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
import uuid

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, event, inspect as sa_inspect, select, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from backend.domains.v4_ledger.models import (
    V4CategoryModel,
    V4ExternalCategoryMappingModel,
    V4SchemaMetaModel,
)
from backend.infrastructure.persistence.models.user import UserModel  # noqa: F401

V4_BASELINE_VERSION = "v4.02.1"
V4_ALEMBIC_HEAD = "v4_002"
V4_UPGRADABLE_REVISIONS = frozenset({"v4_001"})
V4_PLUGGY_MAPPING_VERSION = "v4.pluggy.v1"

V4_REQUIRED_TABLES = frozenset({
    "v4_alembic_version",
    "users",
    "security_session_versions",
    "security_events",
    "security_password_attempts",
    "v4_schema_meta",
    "v4_owner_authorizations",
    "v4_connections",
    "v4_accounts",
    "v4_account_external_links",
    "v4_observations",
    "v4_account_balances",
    "v4_transactions",
    "v4_transaction_revisions",
    "v4_investment_observations",
    "v4_resource_coverage",
    "v4_sync_runs",
    "v4_sync_cursors",
    "v4_investment_probes",
    "v4_categories",
    "v4_external_category_mappings",
    "v4_classification_rules",
    "v4_holder_memory",
    "v4_transaction_classifications",
    "v4_classification_events",
})

# SQLite internal sequence table may appear automatically due to AUTOINCREMENT on security_events
V4_ALLOWED_TABLES = V4_REQUIRED_TABLES | frozenset({"sqlite_sequence"})

V4_REQUIRED_TRIGGERS = frozenset({
    "tr_v4_observations_no_update",
    "tr_v4_observations_no_delete",
    "tr_v4_tx_revisions_no_update",
    "tr_v4_tx_revisions_no_delete",
    "tr_v4_cls_events_no_update",
    "tr_v4_cls_events_no_delete",
    "tr_v4_categories_parent_owner_ins",
    "tr_v4_categories_parent_owner_upd",
    "tr_v4_tx_cls_cat_owner_ins",
    "tr_v4_tx_cls_cat_owner_upd",
    "tr_v4_rules_cat_owner_ins",
    "tr_v4_rules_cat_owner_upd",
    "tr_v4_memory_cat_owner_ins",
    "tr_v4_memory_cat_owner_upd",
    "tr_v4_ext_cat_map_system_ins",
    "tr_v4_ext_cat_map_system_upd",
})

V4_REQUIRED_INDEXES = frozenset({
    "ux_v4_tx_canonical_source_identity",
    "ux_v4_active_external_account",
})

# Essential composite (owner_id, <fk>) targets that MUST exist on child tables
V4_REQUIRED_COMPOSITE_FKS: dict[str, set[tuple[str, tuple[str, ...]]]] = {
    "v4_transactions": {
        ("v4_accounts", ("owner_id", "account_id")),
        ("v4_connections", ("owner_id", "connection_id")),
        ("v4_observations", ("owner_id", "latest_observation_id")),
    },
    "v4_observations": {
        ("v4_connections", ("owner_id", "connection_id")),
        ("v4_accounts", ("owner_id", "account_id")),
    },
    "v4_account_balances": {
        ("v4_connections", ("owner_id", "connection_id")),
        ("v4_accounts", ("owner_id", "account_id")),
        ("v4_observations", ("owner_id", "observation_id")),
    },
    "v4_transaction_classifications": {
        ("v4_transactions", ("owner_id", "transaction_id")),
    },
    "v4_classification_events": {
        ("v4_transactions", ("owner_id", "transaction_id")),
    },
    "v4_sync_runs": {
        ("v4_connections", ("owner_id", "connection_id")),
    },
    "v4_sync_cursors": {
        ("v4_connections", ("owner_id", "connection_id")),
    },
    "v4_investment_probes": {
        ("v4_connections", ("owner_id", "connection_id")),
    },
}

_SYSTEM_CATEGORIES: tuple[tuple[str, str, str, str], ...] = (
    ("cat_alimentacao", "alimentacao", "Alimentação", "EXPENSE"),
    ("cat_supermercado", "supermercado", "Supermercado", "EXPENSE"),
    ("cat_restaurantes", "restaurantes", "Restaurantes e Bares", "EXPENSE"),
    ("cat_moradia", "moradia", "Moradia", "EXPENSE"),
    ("cat_transporte", "transporte", "Transporte", "EXPENSE"),
    ("cat_saude", "saude", "Saúde", "EXPENSE"),
    ("cat_educacao", "educacao", "Educação", "EXPENSE"),
    ("cat_lazer", "lazer", "Lazer e Assinaturas", "EXPENSE"),
    ("cat_compras", "compras", "Compras", "EXPENSE"),
    ("cat_servicos", "servicos", "Serviços e Utilidades", "EXPENSE"),
    ("cat_tarifas_impostos", "tarifas-impostos", "Tarifas e Impostos", "EXPENSE"),
    ("cat_salario", "salario", "Salário e Renda", "INCOME"),
    ("cat_rendimentos", "rendimentos", "Rendimentos e Proventos", "INCOME"),
    ("cat_transferencia", "transferencia", "Transferência entre Contas", "TRANSFER"),
    ("cat_pagamento_fatura", "pagamento-fatura", "Pagamento de Fatura", "CARD_PAYMENT"),
    ("cat_investimentos", "investimentos", "Investimentos", "INVESTMENT"),
    ("cat_estorno", "estorno", "Estorno / Reembolso", "REFUND"),
)

_PLUGGY_CATEGORY_MAPPINGS: tuple[tuple[str, str, str | None, str | None, str], ...] = (
    ("05010000", "Supermarkets", "cat_supermercado", "EXPENSE", "EXACT"),
    ("05020000", "Food delivery", "cat_restaurantes", "EXPENSE", "EXACT"),
    ("05030000", "Eating out", "cat_restaurantes", "EXPENSE", "EXACT"),
    ("07010000", "Pharmacy", "cat_saude", "EXPENSE", "EXACT"),
    ("08010000", "Urban transportation", "cat_transporte", "EXPENSE", "EXACT"),
    ("08020000", "Gas stations", "cat_transporte", "EXPENSE", "EXACT"),
    ("06010000", "Housing", "cat_moradia", "EXPENSE", "EXACT"),
    ("09010000", "Digital services", "cat_lazer", "EXPENSE", "EXACT"),
    ("04010000", "Online shopping", "cat_compras", "EXPENSE", "EXACT"),
    ("01010000", "Income", "cat_salario", "INCOME", "EXACT"),
    ("02010000", "Bank fees", "cat_tarifas_impostos", "EXPENSE", "EXACT"),
    ("03000000", "Transfers", None, None, "GENERIC"),
    ("99000000", "Other", None, None, "GENERIC"),
)


class V4SchemaGuardError(RuntimeError):
    """Raised when the target SQLite database violates the strict V3/V4 schema boundary."""


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _enable_sqlite_foreign_keys(engine: Engine) -> None:
    if engine.dialect.name != "sqlite":
        return

    @event.listens_for(engine, "connect")
    def _set_fk(dbapi_connection, _record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()


def _build_v4_alembic_config(db_url: str) -> Config:
    migrations_dir = Path(__file__).resolve().parent / "migrations"
    cfg = Config()
    cfg.set_main_option("script_location", str(migrations_dir))
    cfg.set_main_option("sqlalchemy.url", db_url)
    return cfg


def _verify_sqlite_structural_protections(conn) -> None:
    """Verify triggers, identity indexes, and essential composite foreign keys on SQLite."""
    # 1. Verify ALL mandatory triggers exist (append-only RAW/audit + cross-owner taxonomy)
    present_triggers = dict(
        conn.execute(text("SELECT name, sql FROM sqlite_master WHERE type = 'trigger'")).all()
    )
    missing_triggers = sorted(V4_REQUIRED_TRIGGERS - present_triggers.keys())
    if missing_triggers:
        raise V4SchemaGuardError(
            f"V4_SCHEMA_MISSING_TRIGGERS: database is missing required protection triggers ({', '.join(missing_triggers)})."
        )

    for prefix, table in (
        ("tr_v4_observations", "v4_observations"),
        ("tr_v4_tx_revisions", "v4_transaction_revisions"),
        ("tr_v4_cls_events", "v4_classification_events"),
    ):
        for operation in ("update", "delete"):
            name = f"{prefix}_no_{operation}"
            expected = (
                f"create trigger {name} before {operation} on {table} "
                f"begin select raise(abort, '{table} is append-only'); end"
            )
            actual = " ".join((present_triggers[name] or "").lower().strip().rstrip(";").split())
            if actual != expected:
                raise V4SchemaGuardError(f"V4_SCHEMA_INVALID_RAW_TRIGGER: {name}.")

    # 2. Verify named identity indexes exist
    present_indexes = {
        r[0]
        for r in conn.execute(text("SELECT name FROM sqlite_master WHERE type = 'index'")).fetchall()
    }
    missing_indexes = sorted(V4_REQUIRED_INDEXES - present_indexes)
    if missing_indexes:
        raise V4SchemaGuardError(
            f"V4_SCHEMA_MISSING_INDEXES: database is missing required identity indexes ({', '.join(missing_indexes)})."
        )

    # 3. Verify v4_observations unique idempotency index includes connection_id
    obs_unique_cols: list[tuple[str, ...]] = []
    for idx_row in conn.execute(text("PRAGMA index_list('v4_observations')")).fetchall():
        # row: (seq, name, unique, origin, partial)
        if idx_row[2] == 1:
            idx_name = idx_row[1]
            cols = tuple(
                c[2] for c in conn.execute(text(f"PRAGMA index_info('{idx_name}')")).fetchall()
            )
            obs_unique_cols.append(cols)
    if ("owner_id", "connection_id", "source_namespace", "idempotency_hash") not in obs_unique_cols:
        raise V4SchemaGuardError(
            "V4_SCHEMA_OBS_IDENTITY_MISMATCH: v4_observations lacks connection-scoped idempotency unique constraint."
        )

    # 4. Verify essential composite (owner_id, ...) foreign keys
    for table_name, required_fks in V4_REQUIRED_COMPOSITE_FKS.items():
        fk_groups: dict[int, tuple[str, list[str]]] = {}
        for fk_row in conn.execute(text(f"PRAGMA foreign_key_list('{table_name}')")).fetchall():
            # (id, seq, table, from, to, on_update, on_delete, match)
            fk_id, _seq, ref_table, from_col = fk_row[0], fk_row[1], fk_row[2], fk_row[3]
            if fk_id not in fk_groups:
                fk_groups[fk_id] = (ref_table, [])
            fk_groups[fk_id][1].append(from_col)
        found = {(ref_t, tuple(cols)) for ref_t, cols in fk_groups.values()}
        missing_fks = required_fks - found
        if missing_fks:
            raise V4SchemaGuardError(
                f"V4_SCHEMA_MISSING_FOREIGN_KEYS: table {table_name} missing composite FKs {sorted(missing_fks)}."
            )


def assert_not_v3_database(
    engine: Engine, *, allow_empty: bool = True, allow_upgradable: bool = False
) -> bool:
    """Strict fail-closed boundary guard verifying tables, revision, metadata, FKs, indexes & triggers.

    Returns True when the database needs `alembic upgrade head` (empty DB or valid upgradable V4
    revision when `allow_upgradable=True`), or False when already at `V4_ALEMBIC_HEAD`.
    """
    inspector = sa_inspect(engine)
    existing = set(inspector.get_table_names())

    if not existing:
        if allow_empty:
            return True
        raise V4SchemaGuardError(f"V4_SCHEMA_NOT_INITIALIZED: empty database has not been upgraded to {V4_ALEMBIC_HEAD}.")

    unexpected = sorted(existing - V4_ALLOWED_TABLES)
    if unexpected:
        raise V4SchemaGuardError(
            "V4_BASELINE_REFUSED_ON_V3_DATABASE: target SQLite contains non-V4 / legacy tables "
            f"({', '.join(unexpected)}). Mixed or V3 databases are strictly refused."
        )

    with engine.connect() as conn:
        if "v4_alembic_version" not in existing or "v4_schema_meta" not in existing:
            missing = sorted(V4_REQUIRED_TABLES - existing)
            raise V4SchemaGuardError(
                "V4_SCHEMA_PARTIAL_OR_UNRECOGNIZED: missing required V4 tables "
                f"({', '.join(missing)})."
            )
        revs = [r[0] for r in conn.execute(text("SELECT version_num FROM v4_alembic_version")).fetchall()]
        marker = conn.execute(
            text("SELECT value FROM v4_schema_meta WHERE key = 'baseline_kind'")
        ).fetchone()
        if marker != ("V4_CLEAN_NEUTRAL",):
            raise V4SchemaGuardError("V4_SCHEMA_META_INVALID: missing V4_CLEAN_NEUTRAL marker.")

        if allow_upgradable and len(revs) == 1 and revs[0] in V4_UPGRADABLE_REVISIONS:
            return True

        if revs != [V4_ALEMBIC_HEAD]:
            raise V4SchemaGuardError(
                f"V4_SCHEMA_REVISION_MISMATCH: expected [{V4_ALEMBIC_HEAD}], found {revs!r}."
            )

        missing = sorted(V4_REQUIRED_TABLES - existing)
        if missing:
            raise V4SchemaGuardError(
                "V4_SCHEMA_PARTIAL_OR_UNRECOGNIZED: missing required V4 tables "
                f"({', '.join(missing)})."
            )

        if engine.dialect.name == "sqlite":
            _verify_sqlite_structural_protections(conn)

    return False


def seed_canonical_taxonomy(db: Session) -> None:
    """Idempotently seed canonical V4 system categories and versioned Pluggy external mappings."""
    now = _now_iso()
    existing_cats = set(db.execute(select(V4CategoryModel.id)).scalars().all())
    for cat_id, slug, display_name, nature in _SYSTEM_CATEGORIES:
        if cat_id in existing_cats:
            continue
        db.add(
            V4CategoryModel(
                id=cat_id,
                owner_id=None,
                slug=slug,
                display_name=display_name,
                parent_id=None,
                default_economic_nature=nature,
                is_system=True,
                archived=False,
                revision=1,
                created_at=now,
                updated_at=now,
            )
        )
    db.flush()

    existing_maps = set(
        db.execute(
            select(V4ExternalCategoryMappingModel.external_category_id).where(
                V4ExternalCategoryMappingModel.source_namespace == "PLUGGY",
                V4ExternalCategoryMappingModel.mapping_version == V4_PLUGGY_MAPPING_VERSION,
            )
        ).scalars().all()
    )
    for ext_id, ext_name, cat_id, nature, quality in _PLUGGY_CATEGORY_MAPPINGS:
        if ext_id in existing_maps:
            continue
        db.add(
            V4ExternalCategoryMappingModel(
                id=str(uuid.uuid4()),
                source_namespace="PLUGGY",
                external_category_id=ext_id,
                external_category_name=ext_name,
                canonical_category_id=cat_id,
                default_economic_nature=nature,
                mapping_quality=quality,
                mapping_version=V4_PLUGGY_MAPPING_VERSION,
            )
        )
    db.flush()


def init_v4_database(target: Engine | Path | str) -> dict[str, str]:
    """Initialize a clean V4 SQLite database via dedicated Alembic `v4_001` (fails closed on V3/mixed/tampered DBs)."""
    owns_engine = not isinstance(target, Engine)
    if owns_engine:
        path = Path(target)
        path.parent.mkdir(parents=True, exist_ok=True)
        db_url = f"sqlite:///{path.as_posix()}"
        engine = create_engine(db_url, future=True)
    else:
        engine = target
        db_url = str(engine.url)

    _enable_sqlite_foreign_keys(engine)
    try:
        needs_upgrade = assert_not_v3_database(engine, allow_empty=True, allow_upgradable=True)
        if needs_upgrade:
            cfg = _build_v4_alembic_config(db_url)
            with engine.connect() as conn:
                cfg.attributes["connection"] = conn
                command.upgrade(cfg, "head")

        now = _now_iso()
        with Session(engine) as db:
            for key, val in (
                ("baseline_kind", "V4_CLEAN_NEUTRAL"),
                ("schema_version", V4_BASELINE_VERSION),
                ("alembic_revision", V4_ALEMBIC_HEAD),
                ("pluggy_mapping_version", V4_PLUGGY_MAPPING_VERSION),
            ):
                existing = db.get(V4SchemaMetaModel, key)
                if existing is None:
                    db.add(V4SchemaMetaModel(key=key, value=val, updated_at=now))
                else:
                    existing.value = val
                    existing.updated_at = now
            seed_canonical_taxonomy(db)
            db.commit()

        assert_not_v3_database(engine, allow_empty=False)
        if engine.dialect.name == "sqlite":
            with engine.connect() as conn:
                qc = conn.execute(text("PRAGMA quick_check")).fetchone()
                if qc != ("ok",):
                    raise V4SchemaGuardError(f"SQLite quick_check failed: {qc}")
                fk = conn.execute(text("PRAGMA foreign_key_check")).fetchone()
                if fk is not None:
                    raise V4SchemaGuardError(f"SQLite foreign_key_check failed: {fk}")

        return {
            "baseline_kind": "V4_CLEAN_NEUTRAL",
            "schema_version": V4_BASELINE_VERSION,
            "alembic_revision": V4_ALEMBIC_HEAD,
            "pluggy_mapping_version": V4_PLUGGY_MAPPING_VERSION,
        }
    finally:
        if owns_engine:
            engine.dispose()


def ensure_v4_schema_ready(db: Session) -> None:
    """Recheck protected structure when the session's bind or SQLite schema cookie changes."""
    bind = db.get_bind()
    engine = bind if isinstance(bind, Engine) else bind.engine
    if engine.dialect.name != "sqlite":
        assert_not_v3_database(engine, allow_empty=False)
        return
    conn = db.connection()
    cookie = conn.exec_driver_sql("PRAGMA schema_version").scalar_one()
    identity = (engine, cookie)
    if db.info.get("v4_schema_verified") == identity:
        return
    assert_not_v3_database(engine, allow_empty=False)
    db.info["v4_schema_verified"] = identity

"""Build disposable SQLite images through the OFFICIAL Alembic chain (no create_all, no hand-made schema).

Run as a separate process (settings and disposable-root guards are process-global):

    python -m tests.support.data_hub_chain_fixture

It reproduces the operational situation faithfully:
  1. official chain up to `e4b6a2c9d713` (the revision of the real financial database) + synthetic
     Pierre rows, certificate and users (same seeding used by the financial E2E fixture);
  2. extra deterministic Pierre rows used by the Data Hub scenarios;
  3. `pre` image copied BEFORE the Data Hub migration;
  4. official `alembic upgrade f2c8d4a1b905` on the populated database, then integrity checks,
     data-preservation proof, downgrade-with-empty-tables rehearsal and re-upgrade;
  5. `head` image copied AFTER the upgrade.

It prints one JSON document with paths and evidence. Never touches an operational database.
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import sqlite3
import sys
from pathlib import Path

os.environ["FIN_E2E_SCHEMA_REVISION"] = "e4b6a2c9d713"

from tests.e2e.financial_control_fastapi import (  # noqa: E402
    EMAIL,
    PASSWORD,
    _isolate_environment,
    _migrate_and_seed,
)

DATA_HUB_REVISION = "f2c8d4a1b905"


def _ledger_digest(path: Path) -> dict:
    with sqlite3.connect(path) as conn:
        out = {}
        for table in ("accounts", "transactions", "categories", "governance_audit_log", "users"):
            rows = conn.execute(f"SELECT * FROM {table} ORDER BY 1, 2").fetchall()
            out[table] = {
                "rows": len(rows),
                "sha256": hashlib.sha256(json.dumps(rows, default=str).encode()).hexdigest(),
            }
        return out


def _seed_extra_pierre_rows() -> None:
    from datetime import datetime
    from decimal import Decimal

    from backend.database.session import SessionLocal
    from backend.domains.pierre.models import Account, Transaction

    def tx(external_id, description, amount, kind, day, classification, account="synthetic-account"):
        return Transaction(
            provider="pierre", external_id=external_id,
            account_provider="pierre", account_external_id=account,
            description=description, category="Synthetic services",
            amount=Decimal(amount), currency="BRL", date=datetime(2026, 3, day),
            status="POSTED", type=kind, manual_transaction=False,
            governance_status="CLASSIFIED", economic_classification=classification,
        )

    with SessionLocal() as db:
        db.add(Account(provider="pierre", external_id="synthetic-card", name="Synthetic card", type="CREDIT"))
        db.flush()
        db.add_all([
            tx("stmt-debit-1", "MERCADO CENTRAL", "100.50", "DEBIT", 5, "SAIDA"),
            tx("stmt-credit-1", "SALARIO EMPRESA", "2500.00", "CREDIT", 6, "ENTRADA"),
            tx("stmt-debit-2", "FARMACIA SAUDE", "42.10", "DEBIT", 7, "SAIDA"),
            tx("card-debit-1", "LIVRARIA CARTAO", "59.90", "DEBIT", 8, "SAIDA", account="synthetic-card"),
        ])
        db.commit()


def main() -> None:
    db_path, certificate = _isolate_environment(38999)
    _migrate_and_seed(db_path, certificate)
    _seed_extra_pierre_rows()

    from alembic import command
    from alembic.config import Config

    pre_image = db_path.with_name("pre.sqlite")
    with sqlite3.connect(db_path) as source, sqlite3.connect(pre_image) as target:
        source.backup(target)
    before = _ledger_digest(db_path)
    with sqlite3.connect(db_path) as conn:
        revision_before = conn.execute("SELECT version_num FROM alembic_version").fetchone()[0]

    config = Config("alembic.ini")
    command.upgrade(config, DATA_HUB_REVISION)

    with sqlite3.connect(db_path) as conn:
        revision_after = conn.execute("SELECT version_num FROM alembic_version").fetchone()[0]
        integrity = conn.execute("PRAGMA integrity_check").fetchone()[0]
        fk_violations = conn.execute("PRAGMA foreign_key_check").fetchall()
        tables = sorted(
            r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table' AND name LIKE 'data_hub_%'")
        )
        triggers = sorted(
            r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='trigger' AND name LIKE 'trg_data_hub_%'")
        )
    after = _ledger_digest(db_path)

    # Rehearse downgrade with empty Data Hub tables, then upgrade again (no destructive path).
    command.downgrade(config, "e4b6a2c9d713")
    with sqlite3.connect(db_path) as conn:
        remaining = conn.execute("SELECT count(*) FROM sqlite_master WHERE name LIKE '%data_hub%'").fetchone()[0]
        downgraded_revision = conn.execute("SELECT version_num FROM alembic_version").fetchone()[0]
    downgraded_digest = _ledger_digest(db_path)
    command.upgrade(config, DATA_HUB_REVISION)

    head_image = db_path.with_name("head.sqlite")
    with sqlite3.connect(db_path) as source, sqlite3.connect(head_image) as target:
        source.backup(target)

    print(json.dumps({
        "root": str(db_path.parent),
        "pre": str(pre_image),
        "head": str(head_image),
        "email": EMAIL,
        "password": PASSWORD,
        "revision_before": revision_before,
        "revision_after": revision_after,
        "integrity": integrity,
        "foreign_key_violations": len(fk_violations),
        "data_hub_tables": tables,
        "data_hub_triggers": triggers,
        "ledger_unchanged_by_upgrade": before == after,
        "ledger_unchanged_by_downgrade": before == downgraded_digest,
        "data_hub_objects_after_downgrade": remaining,
        "downgraded_revision": downgraded_revision,
        "ledger_digest": before,
    }))


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:  # fail loudly with a machine-readable marker
        print(json.dumps({"fatal": f"{type(exc).__name__}: {exc}"}))
        sys.exit(1)

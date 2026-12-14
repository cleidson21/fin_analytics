from datetime import datetime
from pathlib import Path
import os
import sqlite3
import sys

from sqlalchemy import event
from sqlalchemy.orm import Session

REPO = Path(os.environ["FIN02_PROOF_REPO"])
sys.path.insert(0, str(REPO / "tests" / "unit"))
from test_local_ledger_restore import ledger
from backend.domains.pierre.models import GovernanceAuditLog, Transaction


def test_patch_fails_with_real_audit_schema_but_passes_with_orm_schema(ledger):
    real = (REPO / "database" / "fin_analytics.db").resolve(strict=True)
    ddl = Path(os.environ["FIN02_PROOF_DDL"]).read_text(encoding="utf-8")
    engine = ledger.sessions.kw["bind"]
    assert Path(engine.url.database).resolve() == ledger.path.resolve() != real
    payload = {"expected_revision": 0, "custom_description": "Oficina fictícia"}
    route = "/api/v1/governance/transactions/pierre/existing/customization"
    with ledger.sessions.begin() as db:
        tx = db.get(Transaction, ("pierre", "existing"))
        tx.status = "PENDING"
        tx.category = "Categoria da fonte"
        tx.economic_classification = "SAIDA"

    with engine.begin() as conn:
        original = conn.exec_driver_sql("SELECT sql FROM sqlite_schema WHERE name='governance_audit_log'").scalar_one()
        assert "CHECK" not in original.upper()
        conn.exec_driver_sql("ALTER TABLE governance_audit_log RENAME TO audit_fixture_original")
        conn.exec_driver_sql(ddl)
        conn.exec_driver_sql("INSERT INTO governance_audit_log SELECT * FROM audit_fixture_original")

    exceptions = []
    @event.listens_for(engine, "handle_error")
    def capture_error(context):
        error = context.original_exception
        exceptions.append((error.sqlite_errorname, str(error), "UPDATE_CUSTOMIZATION" in context.parameters))

    response = ledger.client.patch(route, headers=ledger.headers, json=payload)
    assert response.status_code == 500, response.text
    [(error_type, message, attempted_action)] = exceptions
    assert error_type == "SQLITE_CONSTRAINT_CHECK" and "action IN" in message and attempted_action
    print(f"Real audit DDL on synthetic SQLite: HTTP {response.status_code}, {error_type} on UPDATE_CUSTOMIZATION")
    with ledger.sessions() as db:
        tx = db.get(Transaction, ("pierre", "existing"))
        assert (tx.custom_description, tx.customization_revision, tx.status, tx.economic_classification) == (None, 0, "PENDING", "SAIDA")
        assert db.query(GovernanceAuditLog).count() == 1

    with engine.begin() as conn:
        conn.exec_driver_sql("DROP TABLE governance_audit_log")
        conn.exec_driver_sql("ALTER TABLE audit_fixture_original RENAME TO governance_audit_log")

    control = ledger.client.patch(route, headers=ledger.headers, json=payload)
    assert control.status_code == 200, control.text
    dto = control.json()
    assert dto["customization"]["revision"] == 1
    assert dto["customization"]["effective_category"] == "Categoria da fonte"
    assert dto["customization"]["custom_category"] is None
    assert dto["raw"]["status"] == "PENDING"
    assert dto["governance"]["economic_classification"] == "SAIDA"
    print(f"ORM audit DDL on identical synthetic request: HTTP {control.status_code}")

"""Data Hub 01.3 — structural compatibility with the canonical (Pierre composite) ledger.

Every scenario runs on a SQLite image created by the OFFICIAL Alembic chain (see
`tests/support/data_hub_chain_fixture.py`): `e4b6a2c9d713` seeded with synthetic Pierre rows, then
`f2c8d4a1b905`. No `create_all`, no hand-made tables, no substituted schema, foreign keys ON.
"""
from __future__ import annotations

import concurrent.futures
import hashlib
import json
import sqlite3
import uuid
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

import pytest
from sqlalchemy import func, select, text
from sqlalchemy.exc import DBAPIError, IntegrityError

from backend.application.services.local_ledger_scope import (
    LedgerCertificate, ReviewedAccount, inventory, verify_runtime_scope,
)
from backend.domains.data_hub.confirmation_service import confirm_staging_run
from backend.domains.data_hub.contracts import DataHubError, DataHubErrorCode
from backend.domains.data_hub.ledger_identity import make_account_key, parse_account_key
from backend.domains.data_hub.models import (
    DataHubObservedEntryModel, DataHubStagingRunModel,
)
from backend.domains.pierre.models import Account, Transaction
from tests.support.data_hub_chain import (
    ACCOUNT_BANK, ACCOUNT_CARD, build_env, chain_evidence, confirm_run, create_link, decide,
    ofx_sgml, ofx_txn, ofx_xml, stage_run,
)

API = "/api/v1/governance/data-hub"


def _ledger_snapshot(session) -> dict:
    """Independent digest of every certified-ledger table + the aggregates the engines consume."""
    out = {}
    for table in ("accounts", "transactions", "categories", "governance_audit_log"):
        rows = session.execute(text(f"SELECT * FROM {table} ORDER BY 1, 2")).fetchall()
        out[table] = hashlib.sha256(json.dumps([list(r) for r in rows], default=str).encode()).hexdigest()
    totals = session.execute(text(
        "SELECT economic_classification, strftime('%Y-%m', date) AS month, currency, "
        "SUM(CAST(amount AS TEXT) + 0) FROM transactions "
        "WHERE governance_status = 'CLASSIFIED' GROUP BY 1, 2, 3 ORDER BY 1, 2, 3"
    )).fetchall()
    out["classified_totals"] = [list(map(str, r)) for r in totals]
    out["inventory"] = inventory(session)["legacy_identity_digest"]
    return out


def _certificate_for(session, owner_id: uuid.UUID) -> LedgerCertificate:
    now = datetime.now(timezone.utc)
    accounts = session.execute(select(Account.provider, Account.external_id, Account.name)).all()
    return LedgerCertificate(
        version=1, certificate_id=uuid.uuid4(), installation_id=uuid.uuid4(), generation=uuid.uuid4(),
        user_id=owner_id, database_identity="synthetic", connection_id=uuid.uuid4(),
        connection_fingerprint="synthetic", connection_evidence="synthetic",
        accounts=tuple(ReviewedAccount(provider=p, external_id=i, name=n, evidence="synthetic") for p, i, n in accounts),
        capabilities=frozenset({"read"}), reviewed_inventory_digest="synthetic",
        issued_at=now - timedelta(minutes=1), expires_at=now + timedelta(days=1),
    )


# ---------------------------------------------------------------------------
# P2 — official chain, migration, schema-level protections
# ---------------------------------------------------------------------------


def test_official_chain_upgrade_is_additive_reversible_and_preserves_the_ledger():
    e = chain_evidence()
    assert (e["revision_before"], e["revision_after"]) == ("e4b6a2c9d713", "f2c8d4a1b905")
    assert e["integrity"] == "ok" and e["foreign_key_violations"] == 0
    assert e["data_hub_tables"] == [
        "data_hub_account_links", "data_hub_decision_events", "data_hub_observed_entries",
        "data_hub_staged_entries", "data_hub_staging_runs",
    ]
    assert len(e["data_hub_triggers"]) == 12
    assert e["ledger_unchanged_by_upgrade"] is True
    assert e["ledger_unchanged_by_downgrade"] is True
    assert e["data_hub_objects_after_downgrade"] == 0 and e["downgraded_revision"] == "e4b6a2c9d713"
    # the operational shape is composite-identity: no surrogate ids in the canonical ledger
    with sqlite3.connect(e["head"]) as conn:
        for table in ("accounts", "transactions"):
            assert "id" not in {r[1] for r in conn.execute(f"PRAGMA table_info({table})")}


def test_single_alembic_head_and_no_dependency_on_an_incompatible_revision():
    from alembic.config import Config
    from alembic.script import ScriptDirectory

    script = ScriptDirectory.from_config(Config("alembic.ini"))
    assert script.get_heads() == ["f2c8d4a1b905"]
    assert script.get_revision("f2c8d4a1b905").down_revision == "e4b6a2c9d713"


def test_migration_is_fail_closed_on_foreign_ledger_shapes(tmp_path: Path):
    from alembic.migration import MigrationContext
    from alembic.operations import Operations

    from backend.database.migrations.versions import f2c8d4a1b905_data_hub_governed_confirmation as mig
    from tests.support.data_hub_chain import make_engine

    engine = make_engine(tmp_path / "alien.sqlite")
    with engine.begin() as conn:
        conn.execute(text("CREATE TABLE users (id CHAR(32) PRIMARY KEY)"))
        conn.execute(text("CREATE TABLE accounts (id TEXT PRIMARY KEY, user_id TEXT, provider TEXT, name TEXT, type TEXT)"))
        conn.execute(text("CREATE TABLE transactions (id TEXT PRIMARY KEY, provider TEXT, amount NUMERIC)"))
        with Operations.context(MigrationContext.configure(conn)):
            with pytest.raises(RuntimeError):
                mig.upgrade()
        assert not conn.execute(text("SELECT 1 FROM sqlite_master WHERE name LIKE 'data_hub_%'")).fetchall()
    engine.dispose()


def test_schema_enforces_composite_fk_owner_format_append_only_and_pierre_namespace_protection(tmp_path: Path):
    env = build_env(tmp_path)
    client, Session = env["client"], env["Session"]
    link = create_link(client, ACCOUNT_BANK)
    preview = stage_run(client, link, ofx_xml(ofx_txn("S-1", "20260312", "-10.00", "Item")))
    confirm_run(client, preview, "idem-schema-1")
    now = datetime.now(timezone.utc).isoformat()
    with Session() as db:
        # unknown composite account → FK violation
        with pytest.raises(IntegrityError):
            db.execute(text(
                "INSERT INTO data_hub_account_links (id, owner_id, installation_id, canonical_provider, "
                "canonical_external_id, source_namespace, institution_code, external_account_id, currency_code, "
                "capabilities_json, ownership_evidence_kind, valid_until, created_at, updated_at) VALUES "
                "(:i, :o, 'x', 'pierre', 'does-not-exist', 'OFX', 'a', 'b', 'BRL', '[]', 'k', :n, :n, :n)"
            ), {"i": str(uuid.uuid4()), "o": env["owner_id"].hex, "n": now})
        db.rollback()
        # owner must be the 32-hex storage key of users.id (dashed form is rejected)
        with pytest.raises(IntegrityError):
            db.execute(text(
                "INSERT INTO data_hub_account_links (id, owner_id, installation_id, canonical_provider, "
                "canonical_external_id, source_namespace, institution_code, external_account_id, currency_code, "
                "capabilities_json, ownership_evidence_kind, valid_until, created_at, updated_at) VALUES "
                "(:i, :o, 'x', 'pierre', 'synthetic-account', 'OFX', 'a', 'b', 'BRL', '[]', 'k', :n, :n, :n)"
            ), {"i": str(uuid.uuid4()), "o": str(env["owner_id"]), "n": now})
        db.rollback()
        # admitted facts, staging rows and decisions are append-only
        for statement in (
            "UPDATE data_hub_observed_entries SET description = 'x'",
            "DELETE FROM data_hub_observed_entries",
            "UPDATE data_hub_staged_entries SET description = 'x'",
            "DELETE FROM data_hub_staged_entries",
        ):
            with pytest.raises(DBAPIError, match="DATA_HUB_APPEND_ONLY"):
                db.execute(text(statement))
            db.rollback()
        # confirmed runs and revoked links are final
        with pytest.raises(DBAPIError, match="DATA_HUB_RUN_FINAL"):
            db.execute(text("UPDATE data_hub_staging_runs SET revision = revision + 1"))
        db.rollback()
        # the canonical Pierre namespace can never be claimed by an observed fact
        with pytest.raises(IntegrityError):
            db.execute(text(
                "INSERT INTO data_hub_observed_entries (id, owner_id, run_id, staged_entry_id, account_link_id, "
                "canonical_provider, canonical_external_id, source_namespace, institution_code, external_account_id, "
                "row_fingerprint, entry_type, amount_decimal_text, currency, effective_date, competence_month, "
                "description, document_sha256, parser_id, parser_version, preview_digest, idempotency_key, admitted_at) "
                "SELECT 'forged', owner_id, run_id, staged_entry_id, account_link_id, canonical_provider, "
                "canonical_external_id, 'PIERRE', institution_code, external_account_id, 'forged-fp', entry_type, "
                "amount_decimal_text, currency, effective_date, competence_month, description, document_sha256, "
                "parser_id, parser_version, preview_digest, idempotency_key, admitted_at FROM data_hub_observed_entries"
            ))
        db.rollback()
        # the Pierre account backing a link cannot be deleted from underneath it
        with pytest.raises(IntegrityError):
            db.execute(text("DELETE FROM accounts WHERE provider='pierre' AND external_id='synthetic-account'"))
        db.rollback()
    revoke = client.post(f"{API}/links/{link['link_id']}/revoke", json={"reason": "Revogacao sintetica"})
    assert revoke.status_code == 200
    with Session() as db:
        with pytest.raises(DBAPIError, match="DATA_HUB_REVOKED_LINK_IMMUTABLE"):
            db.execute(text("UPDATE data_hub_account_links SET revision = revision + 1"))
        db.rollback()
        with pytest.raises(DBAPIError, match="DATA_HUB_APPEND_ONLY"):
            db.execute(text("DELETE FROM data_hub_account_links"))
        db.rollback()
    env["engine"].dispose()


def test_account_identity_is_exact_composite_and_never_normalized():
    assert parse_account_key("pierre:synthetic-account").external_id == "synthetic-account"
    assert parse_account_key("PIERRE:a:b:c").external_id == "a:b:c"
    for bad in ("", "synthetic-account", "other:abc", "pierre:", ":abc", "pierre:" + "x" * 97):
        with pytest.raises(DataHubError) as err:
            parse_account_key(bad)
        assert err.value.code is DataHubErrorCode.ACCOUNT_NOT_FOUND
    assert make_account_key("pierre", "x") != make_account_key("PIERRE", "x")


# ---------------------------------------------------------------------------
# P3 — preview on the operational schema, independent of the Data Hub migration
# ---------------------------------------------------------------------------


def test_preview_works_on_the_operational_revision_without_the_migration_and_writes_nothing(tmp_path: Path):
    env = build_env(tmp_path, image="pre", confirmation_enabled=False)
    client, Session = env["client"], env["Session"]
    with Session() as db:
        before = _ledger_snapshot(db)
        assert not db.execute(text("SELECT 1 FROM sqlite_master WHERE name LIKE 'data_hub_%'")).fetchall()
        revision = db.execute(text("SELECT version_num FROM alembic_version")).scalar_one()
    assert revision == "e4b6a2c9d713"

    caps = client.get(f"{API}/capabilities")
    assert caps.status_code == 200
    accounts = {a["account_id"]: a for a in caps.json()["canonical_accounts"]}
    assert set(accounts) == {ACCOUNT_BANK, ACCOUNT_CARD}
    assert accounts[ACCOUNT_BANK]["currency_code"] == "BRL"
    assert caps.json()["authorization_boundary"]["reuses_pierre_certificate"] is False

    document = ofx_xml(
        ofx_txn("P-NEW", "20260310", "-33.30", "Cafeteria")
        + ofx_txn("P-DUP", "20260305", "-100.50", "MERCADO CENTRAL")
    )
    response = client.post(
        f"{API}/preview",
        files={"file": ("extrato.ofx", document, "application/xml")},
        data={"file_format": "OFX_XML", "institution_code": "0341", "external_account_id": "12345-6",
              "declared_currency": "BRL", "ownership_declaration_acknowledged": "true",
              "canonical_account_id": ACCOUNT_BANK},
    )
    assert response.status_code == 200, response.text
    items = {i["fitid"]: i for i in response.json()["items"]}
    assert items["P-NEW"]["effect"] == "NEW_ENTRY"
    assert items["P-DUP"]["effect"] == "PROBABLE_DUPLICATE"
    assert items["P-DUP"]["reason_code"] == "CROSS_PROVIDER_PROBABLE_DUPLICATE"
    assert items["P-DUP"]["matched_reference"] == "ledger:pierre:stmt-debit-1"
    assert response.json()["confirmation_contract"]["financial_writes_performed"] == 0
    totals = response.json()["observed_totals"]
    assert totals["authority"] == "OBSERVED_FILE_ONLY"
    assert totals["in_certified_ledger"] is False
    assert totals["used_by_budget_or_balance_engines"] is False
    assert totals["total_entries"] == 2
    assert totals["inflow_count"] == 0 and totals["outflow_count"] == 2
    assert totals["outflow_total"] == "-133.80" and totals["net_total"] == "-133.80"
    assert totals["earliest_entry_date"] == "2026-03-05" and totals["latest_entry_date"] == "2026-03-10"

    # governed staging/links need the migration → structured 503, not a 500
    for method, path in (("get", "/links"), ("get", "/runs"), ("get", "/observed-entries")):
        r = getattr(client, method)(f"{API}{path}")
        assert (r.status_code, r.json()["detail"]["code"]) == (503, "DATA_HUB_SCHEMA_PENDING")
    assert client.post(f"{API}/confirm").status_code == 403
    with Session() as db:
        assert _ledger_snapshot(db) == before
        assert not db.execute(text("SELECT 1 FROM sqlite_master WHERE name LIKE 'data_hub_%'")).fetchall()
    env["engine"].dispose()


def test_operational_gate_stays_closed_by_default_on_the_migrated_schema(tmp_path: Path):
    env = build_env(tmp_path, confirmation_enabled=False)
    client = env["client"]
    link = create_link(client, ACCOUNT_BANK)
    preview = stage_run(client, link, ofx_xml(ofx_txn("G-1", "20260311", "-5.00", "Tarifa")))
    assert preview["confirmation_contract"]["status"] == "BLOCKED_OPERATIONAL_GATE_CLOSED"
    denied = confirm_run(client, preview, "idem-gate", expect=403)
    assert denied["detail"]["code"] == "DATA_HUB_CONFIRMATION_NOT_AUTHORIZED"
    with env["Session"]() as db:
        assert db.execute(select(func.count()).select_from(DataHubObservedEntryModel)).scalar_one() == 0
    env["engine"].dispose()


# ---------------------------------------------------------------------------
# P4 — integrated journeys on the official chain
# ---------------------------------------------------------------------------


def test_multi_origin_journey_pierre_ofx_xml_sgml_csv_decisions_idempotency_and_consistency(tmp_path: Path):
    env = build_env(tmp_path)
    client, Session = env["client"], env["Session"]
    with Session() as db:
        ledger_before = _ledger_snapshot(db)

    # --- Run A: OFX XML, bank account. One new fact + one coincidence with a Pierre credit.
    link_ofx = create_link(client, ACCOUNT_BANK)
    assert link_ofx["canonical_account_id"] == ACCOUNT_BANK
    assert link_ofx["reuses_pierre_certificate"] is False and link_ofx["reuses_wealth_d3_certificate"] is False
    run_a = stage_run(client, link_ofx, ofx_xml(
        ofx_txn("F-DIV", "20260302", "-80.00", "Farmacia")
        + ofx_txn("F-CRED", "20260306", "2500.00", "SALARIO EMPRESA", kind="CREDIT")
    ))
    a = {i["fitid"]: i for i in run_a["items"]}
    assert a["F-DIV"]["effect"] == "NEW_ENTRY"
    assert a["F-CRED"]["effect"] == "PROBABLE_DUPLICATE"
    assert a["F-CRED"]["matched_reference"] == "ledger:pierre:stmt-credit-1"
    assert run_a["confirmation_readiness"]["ready"] is False
    run_a = decide(client, run_a, [{"row_fingerprint": a["F-CRED"]["row_fingerprint"], "action": "KEEP_EXISTING",
                                    "reason": "Credito ja registrado pelo Pierre"}])
    conf_a = confirm_run(client, run_a, "idem-a")
    assert (conf_a["admitted_count"], conf_a["skipped_count"]) == (1, 1)
    assert conf_a["ledger_writes_performed"] == 0
    assert [e["amount"] for e in conf_a["admitted_entries"]] == ["-80.00"]

    # --- Run B: probable duplicate of a Pierre debit (admit explicitly) + divergence vs a prior Data Hub fact
    run_b = stage_run(client, link_ofx, ofx_xml(
        ofx_txn("F-NEW", "20260310", "-120.50", "Mercado Extra")
        + ofx_txn("F-PROB", "20260305", "-100.50", "MERCADO CENTRAL")
        + ofx_txn("F-DIV", "20260302", "-85.00", "Farmacia")
    ))
    b = {i["fitid"]: i for i in run_b["items"]}
    assert b["F-NEW"]["effect"] == "NEW_ENTRY"
    assert b["F-PROB"]["effect"] == "PROBABLE_DUPLICATE"
    assert b["F-DIV"]["effect"] == "AMOUNT_DIVERGENCE"
    assert b["F-DIV"]["matched_reference"].startswith("observed:")
    bad = client.put(f"{API}/runs/{run_b['run_id']}/decisions", json={
        "expected_revision": run_b["revision"], "preview_digest": run_b["preview_digest"],
        "decisions": [{"row_fingerprint": b["F-DIV"]["row_fingerprint"], "action": "ADMIT_NEW",
                       "reason": "Tentar sobrescrever divergencia"}]})
    assert (bad.status_code, bad.json()["detail"]["code"]) == (422, "DATA_HUB_DIVERGENCE_OVERWRITE_FORBIDDEN")
    early = confirm_run(client, run_b, "idem-early", expect=422)
    assert early["detail"]["code"] == "DATA_HUB_DECISIONS_INCOMPLETE"
    run_b = decide(client, run_b, [
        {"row_fingerprint": b["F-PROB"]["row_fingerprint"], "action": "ADMIT_NEW", "reason": "Segunda compra no mesmo dia"},
        {"row_fingerprint": b["F-DIV"]["row_fingerprint"], "action": "KEEP_EXISTING", "reason": "Manter o valor ja admitido"},
    ])
    conf_b = confirm_run(client, run_b, "idem-b")
    assert (conf_b["admitted_count"], conf_b["skipped_count"]) == (2, 1)
    replay = confirm_run(client, run_b, "idem-b")
    assert replay["idempotent_replay"] is True and replay["admitted_count"] == 2
    conflict = confirm_run(client, run_b, "other-key", expect=409)
    assert conflict["detail"]["code"] == "DATA_HUB_IDEMPOTENCY_CONFLICT"

    # --- Re-import of the same document: exact duplicates, nothing new to admit
    again = stage_run(client, link_ofx, ofx_xml(
        ofx_txn("F-NEW", "20260310", "-120.50", "Mercado Extra")
        + ofx_txn("F-PROB", "20260305", "-100.50", "MERCADO CENTRAL")
    ))
    assert {i["effect"] for i in again["items"]} == {"EXACT_DUPLICATE"}

    # --- Run C: OFX SGML on the card account (different institution/account, same ledger family)
    link_card = create_link(client, ACCOUNT_CARD, institution="0001", external="CARD-9001")
    sgml_run = stage_run(client, link_card, ofx_sgml(), fmt="OFX_SGML", institution="0001", external="CARD-9001")
    assert [i["effect"] for i in sgml_run["items"]] == ["NEW_ENTRY"]
    assert confirm_run(client, sgml_run, "idem-sgml")["admitted_count"] == 1

    # --- Run D: CSV with a row that coincides economically with an OFX fact (multi-origin, never auto-merged)
    link_csv = create_link(client, ACCOUNT_BANK, ns="CSV", institution="BANCO_CSV", external="CC-77")
    csv_doc = (
        "data;valor;descricao;fitid;tipo;moeda\n"
        "10/03/2026;-120,50;Mercado Extra;CSV-01;DEBIT;BRL\n"
        "11/03/2026;-9,99;Streaming;CSV-02;DEBIT;BRL\n"
    ).encode("utf-8")
    run_d = stage_run(client, link_csv, csv_doc, fmt="CSV_VERSIONED", institution="BANCO_CSV", external="CC-77",
                      layout="finanalytics.csv.generic.v1", filename="extrato.csv")
    d = {i["fitid"]: i for i in run_d["items"]}
    assert d["CSV-01"]["effect"] == "PROBABLE_DUPLICATE" and d["CSV-01"]["reason_code"] == "CROSS_PROVIDER_PROBABLE_DUPLICATE"
    assert d["CSV-02"]["effect"] == "NEW_ENTRY"
    run_d = decide(client, run_d, [{"row_fingerprint": d["CSV-01"]["row_fingerprint"], "action": "SKIP_SOURCE",
                                    "reason": "Ja admitido pelo extrato OFX"}])
    assert confirm_run(client, run_d, "idem-csv")["admitted_count"] == 1

    # --- Same FITID on different institutions/accounts is a distinct identity, not a collision
    other_inst = create_link(client, ACCOUNT_CARD, institution="9999", external="OTHER-1")
    same_fitid = stage_run(client, other_inst, ofx_xml(ofx_txn("F-NEW", "20260312", "-7.00", "Outro", kind="DEBIT"),
                                                       fid="9999", acct="OTHER-1"), institution="9999", external="OTHER-1")
    assert [i["effect"] for i in same_fitid["items"]] == ["NEW_ENTRY"]

    # ------------------ consistency: certified ledger untouched, read model exact -----------------
    with Session() as db:
        assert _ledger_snapshot(db) == ledger_before                 # Pierre rows, aggregates, certified inventory
        verify_runtime_scope(db, _certificate_for(db, env["owner_id"]))  # ADR-031 scope still valid
        entries = db.execute(select(DataHubObservedEntryModel)).scalars().all()
        assert len(entries) == 5
        assert {e.source_namespace for e in entries} == {"OFX", "CSV"}
        assert all(e.canonical_ref_kind == "PIERRE_ACCOUNT" and e.document_sha256 and e.parser_version for e in entries)
        assert db.execute(select(func.count()).select_from(Transaction).where(Transaction.provider != "pierre")).scalar_one() == 0
        raw = {(e.canonical_provider + ":" + e.canonical_external_id, e.competence_month, e.currency): Decimal("0")
               for e in entries}
        for e in entries:
            raw[(e.canonical_provider + ":" + e.canonical_external_id, e.competence_month, e.currency)] += Decimal(e.amount_decimal_text)

    summary = client.get(f"{API}/observed-summary").json()
    assert summary["in_certified_ledger"] is False and summary["used_by_budget_or_balance_engines"] is False
    reported = {(i["canonical_account_id"], i["competence_month"], i["currency"]): i for i in summary["items"]}
    assert set(reported) == set(raw)
    for key, item in reported.items():
        assert Decimal(item["net"]) == raw[key]
        assert Decimal(item["inflow"]) + Decimal(item["outflow"]) == Decimal(item["net"])
    assert Decimal(reported[(ACCOUNT_BANK, "2026-03", "BRL")]["net"]) == Decimal("-80.00") + Decimal("-120.50") + Decimal("-100.50") + Decimal("-9.99")
    assert Decimal(reported[(ACCOUNT_CARD, "2026-03", "BRL")]["net"]) == Decimal("-15.00")

    listing = client.get(f"{API}/observed-entries", params={"limit": 2}).json()
    assert listing["total"] == 5 and len(listing["items"]) == 2
    assert all(i["authority"] == "OBSERVED_FROM_GOVERNED_DOCUMENT" and i["in_certified_ledger"] is False for i in listing["items"])

    # --- revocation: a replay of an earlier confirmation no longer discloses results
    assert client.post(f"{API}/links/{link_ofx['link_id']}/revoke", json={"reason": "Revogacao sintetica"}).status_code == 200
    after = confirm_run(client, run_b, "idem-b", expect=403)
    assert after["detail"]["code"] == "DATA_HUB_AUTHORIZATION_REVOKED_OR_EXPIRED"
    blocked_stage = client.post(f"{API}/runs", files={"file": ("x.ofx", ofx_xml(ofx_txn("Z", "20260312", "-1.00", "Z")), "application/xml")},
                                data={"file_format": "OFX_XML", "institution_code": "0341", "external_account_id": "12345-6",
                                      "declared_currency": "BRL", "ownership_declaration_acknowledged": "true",
                                      "account_link_id": link_ofx["link_id"]})
    assert blocked_stage.status_code == 403
    with Session() as db:
        assert db.execute(select(func.count()).select_from(DataHubObservedEntryModel)).scalar_one() == 5
    env["engine"].dispose()


def test_links_require_real_composite_account_and_declared_currency_consistent_with_the_ledger(tmp_path: Path):
    env = build_env(tmp_path)
    client = env["client"]
    base = {"source_namespace": "OFX", "institution_code": "0341", "external_account_id": "12345-6", "currency_code": "BRL"}
    assert client.post(f"{API}/links", json={**base, "canonical_account_id": "pierre:does-not-exist"}).status_code == 404
    assert client.post(f"{API}/links", json={**base, "canonical_account_id": "PIERRE:synthetic-account"}).status_code == 404
    assert client.post(f"{API}/links", json={**base, "canonical_account_id": "uuid-like-surrogate"}).status_code == 404
    usd = client.post(f"{API}/links", json={**base, "canonical_account_id": ACCOUNT_BANK, "currency_code": "USD"})
    assert (usd.status_code, usd.json()["detail"]["code"]) == (422, "DATA_HUB_CURRENCY_SCOPE_MISMATCH")
    create_link(client, ACCOUNT_BANK)
    dup = client.post(f"{API}/links", json={**base, "canonical_account_id": ACCOUNT_BANK})
    assert (dup.status_code, dup.json()["detail"]["code"]) == (409, "DATA_HUB_LINK_CONFLICT")
    env["set_actor"](uuid.uuid4())
    foreign = client.get(f"{API}/links")
    assert foreign.status_code == 403 and foreign.json()["detail"]["code"] == "DATA_HUB_OWNER_SCOPE_DENIED"
    env["engine"].dispose()


def test_preview_goes_stale_when_the_pierre_ledger_or_data_hub_baseline_changes(tmp_path: Path):
    env = build_env(tmp_path)
    client, Session = env["client"], env["Session"]
    link = create_link(client, ACCOUNT_BANK)
    doc = ofx_xml(ofx_txn("ST-1", "20260312", "-15.00", "Livraria"))
    run = stage_run(client, link, doc)
    with Session() as db:
        db.execute(text("UPDATE transactions SET amount = 101.00 WHERE external_id = 'stmt-debit-1'"))
        db.commit()
    stale = confirm_run(client, run, "idem-stale-1", expect=409)
    assert stale["detail"]["code"] == "DATA_HUB_PREVIEW_STALE"
    fresh = client.get(f"{API}/runs/{run['run_id']}/preview").json()
    assert confirm_run(client, fresh, "idem-stale-2")["admitted_count"] == 1
    # another run staged before an observed fact arrives becomes stale as well
    run2 = stage_run(client, link, ofx_xml(ofx_txn("ST-2", "20260313", "-16.00", "Papelaria")))
    run3 = stage_run(client, link, ofx_xml(ofx_txn("ST-3", "20260313", "-16.00", "Papelaria")))
    confirm_run(client, run2, "idem-stale-3")
    assert confirm_run(client, run3, "idem-stale-4", expect=409)["detail"]["code"] == "DATA_HUB_PREVIEW_STALE"
    env["engine"].dispose()


def test_confirmation_is_atomic_rolls_back_midway_and_rejects_unsupported_precision(tmp_path: Path):
    env = build_env(tmp_path)
    client, Session = env["client"], env["Session"]
    link = create_link(client, ACCOUNT_BANK)
    run = stage_run(client, link, ofx_xml(
        ofx_txn("R-1", "20260320", "-1.00", "Um") + ofx_txn("R-2", "20260321", "-2.00", "Dois")
        + ofx_txn("R-3", "20260322", "-3.00", "Tres")
    ))
    with Session() as db:
        with pytest.raises(RuntimeError, match="SYNTHETIC_MID_TRANSACTION_FAILURE"):
            confirm_staging_run(
                db, owner_id=env["owner_id"], run_id=run["run_id"], expected_revision=run["revision"],
                preview_digest=run["preview_digest"], idempotency_key="idem-rollback", confirmed_by_holder=True,
                confirmation_enabled=True, fail_after_n_inserts=2,
            )
    with Session() as db:
        assert db.execute(select(func.count()).select_from(DataHubObservedEntryModel)).scalar_one() == 0
        assert db.execute(select(DataHubStagingRunModel.state)).scalar_one() == "STAGED"
        assert db.execute(select(DataHubStagingRunModel.confirmation_idempotency_key)).scalar_one() is None
    assert confirm_run(client, run, "idem-rollback")["admitted_count"] == 3
    precise = stage_run(client, link, ofx_xml(ofx_txn("R-4", "20260323", "-1.005", "Fracao")))
    refused = confirm_run(client, precise, "idem-precise", expect=422)
    assert refused["detail"]["code"] == "DATA_HUB_AMOUNT_PRECISION_UNSUPPORTED"
    with Session() as db:
        assert db.execute(select(func.count()).select_from(DataHubObservedEntryModel)).scalar_one() == 3
    env["engine"].dispose()


def test_concurrent_confirmations_are_serialized_and_never_duplicate_facts(tmp_path: Path):
    env = build_env(tmp_path)
    client, Session = env["client"], env["Session"]
    link = create_link(client, ACCOUNT_BANK)
    run = stage_run(client, link, ofx_xml(ofx_txn("C-1", "20260325", "-4.00", "Conc") + ofx_txn("C-2", "20260326", "-5.00", "Conc2")))

    def attempt(key: str) -> tuple[int, dict]:
        r = client.post(f"{API}/runs/{run['run_id']}/confirm", json={
            "expected_revision": run["revision"], "preview_digest": run["preview_digest"],
            "idempotency_key": key, "confirmed_by_holder": True})
        return r.status_code, r.json()

    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(attempt, ["same", "same", "other-1", "other-2"]))
    ok = [r for r in results if r[0] == 200]
    assert 1 <= len(ok) <= 2                                           # winner (+ idempotent replay of the same key)
    assert all(r[0] in (200, 409) for r in results)
    assert {r[1].get("detail", {}).get("code") for r in results if r[0] == 409} <= {
        "DATA_HUB_IDEMPOTENCY_CONFLICT", "DATA_HUB_REVISION_STALE"}
    with Session() as db:
        assert db.execute(select(func.count()).select_from(DataHubObservedEntryModel)).scalar_one() == 2
    env["engine"].dispose()

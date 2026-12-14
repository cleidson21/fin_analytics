from concurrent.futures import ThreadPoolExecutor
import sqlite3

from alembic import command
from alembic.config import Config
import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from backend.core.config import settings
from backend.database.session import get_db
from backend.main import app
from test_local_ledger_restore import apply_pierre_revision, ledger, AUDIT_REPAIR, OTHER, SECRET, user, JWTService
from test_patrimonial_stabilization import install_patrimonial_schema, seed_patrimonial_history

ROOT = "/api/v1/patrimonial"
REVISION = "73c9a2f1e6b4"
MODULE = f"{REVISION}_add_patrimonial_register"
DAY = "2026-03-31"


@pytest.fixture
def register(ledger, monkeypatch):
    install_patrimonial_schema(ledger)
    seed_patrimonial_history(ledger)
    with ledger.sessions.begin() as db:
        apply_pierre_revision(db.connection(), MODULE)

    def requests_db():
        with ledger.sessions() as db:
            yield db

    monkeypatch.setitem(app.dependency_overrides, get_db, requests_db)
    return ledger


def post(ledger, path, body, status=201):
    response = ledger.client.post(ROOT + path, json=body, headers=ledger.headers)
    assert response.status_code == status, response.text
    return response.json()


def create(ledger, kind, label, *, day=DAY, account=None):
    return post(ledger, "/subjects", {"kind": kind, "label": label, "starts_on": day, "account": account})["id"]


def observation(subject, amount, reconciliation, *, day=DAY, revision=0, currency="BRL"):
    return {
        "subject_id": subject, "reference_date": day, "expected_revision": revision, "amount": amount,
        "currency": currency if amount is not None else None, "reconciliation": reconciliation,
        "evidence_reference": "synthetic_statement",
    }


def attest(ledger, *, day=DAY, revision=0, assets=True, liabilities=True, status=201):
    return post(ledger, "/coverage", {
        "reference_date": day, "expected_revision": revision, "assets_complete": assets,
        "liabilities_complete": liabilities,
        "portfolio_evidence_reference": "myprofit_date_synthetic" if assets else None,
    }, status)


def state(ledger, month="2026-03"):
    response = ledger.client.get(f"{ROOT}/register?month={month}", headers=ledger.headers)
    assert response.status_code == 200, response.text
    return response.json()


def test_explicit_empty_asset_and_liability_universes_are_not_inferred(register):
    before = state(register)["composition"]
    assert before["net_wealth"] is None
    assert before["liabilities_confirmed"] is False
    attest(register)
    after = state(register)["composition"]
    assert after["assets_confirmed"] is True
    assert after["liabilities_confirmed"] is True
    assert after["recognized_liabilities"] == "0.00"
    assert after["net_wealth"] == after["gross_wealth"]


def test_empty_liabilities_with_observed_external_asset(register):
    cash = create(register, "CASH", "Synthetic cash")
    post(register, "/observations", observation(cash, "25.00", "OUTSIDE"))
    attest(register)
    result = state(register)["composition"]
    assert result["recognized_liabilities"] == "0.00"
    assert result["net_wealth"] == result["gross_wealth"]


@pytest.mark.parametrize("ledger", ["legacy_audit"], indirect=True)
def test_previous_schema_refuses_writes_without_changing_ledger(ledger, monkeypatch):
    install_patrimonial_schema(ledger)
    seed_patrimonial_history(ledger)

    def requests_db():
        with ledger.sessions() as db:
            yield db

    monkeypatch.setitem(app.dependency_overrides, get_db, requests_db)
    before = ledger.snapshot()
    assert state(ledger) == {"available": False}
    assert post(ledger, "/subjects", {
        "kind": "CASH", "label": "Conta anterior", "starts_on": DAY,
    }, 503)["detail"] == {"code": "PATRIMONIAL_SCHEMA_PENDING"}
    assert ledger.snapshot() == before


@pytest.mark.parametrize("ledger", ["legacy_audit"], indirect=True)
def test_composition_revisions_scope_and_quit_claim(register):
    cash = create(register, "CASH", "Conta A", account={"provider": "pierre", "external_id": "account-a"})
    custody = create(register, "INVESTMENT", "Custódia MyProfit")
    debt = create(register, "LIABILITY", "Obrigação A")
    assert post(register, "/observations", observation(cash, "2500.00", "OUTSIDE")) == {"revision": 1}
    post(register, "/observations", observation(custody, "734.01", "INCLUDED"))
    post(register, "/observations", observation(debt, "1750.00", "LIABILITY"))
    before = state(register)
    assert before["composition"]["gross_wealth"] is None
    assert before["composition"]["bank_availability"] == "2500.00"
    assert before["composition"]["recognized_liabilities"] == "1750.00"

    assert attest(register, liabilities=False) == {"revision": 1}
    assert state(register)["composition"]["gross_wealth"] == "3234.01"
    assert state(register)["composition"]["net_wealth"] is None
    attest(register, revision=1)
    consolidated = state(register)["composition"]
    assert consolidated["coverage"] == "COMPLETE"
    assert consolidated["net_wealth"] == "1484.01"
    assert consolidated["reference_date"] == DAY
    dashboard = register.client.get("/api/v1/dashboard/wealth?month=2026-03", headers=register.headers)
    assert dashboard.json()["net_wealth"] == "1484.01"

    # Partial repayment is a new observation on its effective date. The old one remains.
    post(register, "/observations", observation(debt, "250.00", "LIABILITY", day="2026-04-01"))
    april = state(register, "2026-04")["composition"]
    assert april["recognized_liabilities"] == "250.00"
    assert april["gross_wealth"] is None and april["net_wealth"] is None
    assert state(register)["composition"]["net_wealth"] == "1484.01"
    post(register, "/observations", observation(debt, "0", "LIABILITY", day="2026-04-02"))
    assert state(register, "2026-04")["composition"]["recognized_liabilities"] == "0.00"

    before = state(register)
    assert post(register, "/observations", observation(debt, "1", "LIABILITY"), 409)["detail"]["code"] == "PATRIMONIAL_REVISION_CONFLICT"
    assert state(register) == before
    post(register, "/observations", observation(debt, None, None, revision=1))
    result = state(register)
    assert result["composition"]["net_wealth"] is None
    assert result["composition"]["gross_wealth"] == "3234.01"
    assert [row["amount"] for row in result["observations"] if row["subject_id"] == debt] == [None, "1750.00"]

    series = register.client.get(f"{ROOT}/history?window=ALL", headers=register.headers).json()["series"]
    assert [point["month"] for point in series] == ["2026-01", "2026-02", "2026-03", "2026-04"]
    assert series[1]["coverage"] == "UNAVAILABLE" and series[1]["investment_portfolio"] is None
    assert series[2]["gross_wealth"] == "3234.01" and series[2]["net_wealth"] is None
    assert series[3]["bank_availability"] is None
    for statement in (
        "UPDATE patrimonial_observations SET minor_units = 0",
        "DELETE FROM patrimonial_coverage",
        "UPDATE patrimonial_subjects SET label = 'changed'",
    ):
        with register.sessions() as db, pytest.raises(IntegrityError, match="append-only"):
            db.execute(text(statement))


@pytest.mark.parametrize("ledger", ["legacy_audit"], indirect=True)
def test_date_currency_scope_and_concurrent_revision(register):
    subject = create(register, "CASH", "Caixa")
    expected_component = create(register, "INVESTMENT", "Custódia em outra data", day="2026-03-30")
    post(register, "/observations", observation(subject, "50", "OUTSIDE"))
    post(register, "/observations", observation(expected_component, "100.00", "OUTSIDE", day="2026-03-30"))
    assert attest(register, liabilities=False, status=422)["detail"]["code"] == "PATRIMONIAL_COVERAGE_INCOMPLETE"
    post(register, "/observations", observation(expected_component, "100.00", "OUTSIDE", currency="USD"))
    assert "FX_SCHEMA_PENDING" in state(register)["composition"]["reasons"]
    assert attest(register, liabilities=False, status=422)["detail"]["code"] == "PATRIMONIAL_COVERAGE_INCOMPLETE"

    def revise(amount):
        response = register.client.post(ROOT + "/observations", headers=register.headers,
            json=observation(subject, amount, "OUTSIDE", revision=1))
        return response.status_code

    with ThreadPoolExecutor(max_workers=2) as workers:
        assert sorted(workers.map(revise, ("70.00", "80.00"))) == [201, 409]
    assert [row["revision"] for row in state(register)["observations"] if row["subject_id"] == subject] == [2, 1]
    with register.sessions.begin() as db:
        db.add(user(OTHER))
    other_token = JWTService(SECRET, 60, 7).create_access_token(OTHER)
    response = register.client.get(f"{ROOT}/register?month=2026-03", headers={"Authorization": f"Bearer {other_token}"})
    assert response.status_code == 403
    assert register.client.get(f"{ROOT}/register?month=2026-03").status_code == 401


@pytest.mark.parametrize("ledger", ["legacy_audit"], indirect=True)
def test_official_revision_upgrade_and_empty_downgrade(ledger, monkeypatch):
    assert sqlite3.sqlite_version == "3.54.1"
    # The repository's historical roots share table names. Use the existing
    # physical ledger fixture and the actual FIN-02 upgrade as predecessor.
    install_patrimonial_schema(ledger)
    with ledger.sessions.begin() as db:
        apply_pierre_revision(db.connection(), AUDIT_REPAIR)
    file = ledger.path
    monkeypatch.setattr(settings, "DATABASE_URL", f"sqlite:///{file.as_posix()}")
    config = Config("alembic.ini")
    command.stamp(config, "a8c42e0f135d")
    command.upgrade(config, REVISION)
    with sqlite3.connect(file) as db:
        db.execute("PRAGMA foreign_keys=ON")
        assert db.execute("SELECT version_num FROM alembic_version").fetchone() == (REVISION,)
        assert db.execute("PRAGMA integrity_check").fetchone() == ("ok",)
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []
        assert db.execute("SELECT count(*) FROM sqlite_schema WHERE type='trigger' AND name LIKE 'patrimonial_%'").fetchone() == (6,)
    command.downgrade(config, "a8c42e0f135d")
    with sqlite3.connect(file) as db:
        assert db.execute("SELECT count(*) FROM sqlite_schema WHERE name LIKE 'patrimonial_%'").fetchone() == (0,)

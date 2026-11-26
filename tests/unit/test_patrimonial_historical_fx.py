from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
import sqlite3

from alembic import command
from alembic.config import Config
import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from backend.application.services.patrimonial_fx_acquisition import acquire_patrimonial_fx
from backend.core.config import settings
from backend.domains.patrimonial.historical_fx import FX_KEY, HistoricalPatrimonialFX
from backend.infrastructure.external.bcb_sgs_adapter import BCBSGSAdapter
from backend.infrastructure.external.bcb_sgs_client import BCBSGSClient
from test_patrimonial_register import (
    DAY, ROOT, apply_pierre_revision, attest, create, ledger, observation, post, register, state,
)


TARGET = "8f6fa1b2c49e"
EXTERNAL = "4f9c2d7e1a6b_add_external_context_store"
UTC = timezone.utc
CUT = datetime(2026, 4, 20, 15, tzinfo=UTC)


@pytest.fixture
def fx(register, monkeypatch):
    with register.sessions.begin() as db:
        apply_pierre_revision(db.connection(), EXTERNAL)
    monkeypatch.setattr(settings, "DATABASE_URL", f"sqlite:///{register.path.as_posix()}")
    config = Config("alembic.ini")
    command.stamp(config, "73c9a2f1e6b4")
    command.upgrade(config, TARGET)
    return register, config


def adapter(calls, rows, *, status=200):
    def serve(request):
        assert request.url.host == "api.bcb.gov.br"
        assert request.url.path == "/dados/serie/bcdata.sgs.1/dados"
        calls.append((request.url.params["dataInicial"], request.url.params["dataFinal"]))
        return httpx.Response(status, json=rows)

    client = httpx.Client(transport=httpx.MockTransport(serve))
    return client, BCBSGSAdapter(BCBSGSClient(
        http_client=client, max_attempts=1, utc_clock=lambda: CUT,
    ))


def convert(ledger, day, value="12.00", currency="USD", known_at=CUT):
    with ledger.sessions() as db:
        return HistoricalPatrimonialFX(db, known_at=known_at).convert(Decimal(value), currency, day)


@pytest.mark.parametrize("ledger", ["legacy_audit"], indirect=True)
def test_proved_coverage_exact_earlier_boundary_cache_and_future(fx):
    ledger, _ = fx
    calls = []
    client, provider = adapter(calls, [
        {"data": "27/03/2026", "valor": "5.5000"},
        {"data": "02/04/2026", "valor": "6.1000"},
    ])
    def acquire(_):
        return acquire_patrimonial_fx(ledger.sessions, provider, date(2026, 3, 26), date(2026, 4, 3), utc_clock=lambda: CUT)

    with client, ThreadPoolExecutor(max_workers=2) as workers:
        results = list(workers.map(acquire, range(2)))
    assert {result["status"] for result in results} == {"SUCCESS", "CACHED"}
    assert calls == [("26/03/2026", "03/04/2026")]
    assert results[0]["acquisition_id"] == results[1]["acquisition_id"]
    exact = convert(ledger, "2026-03-27", "0.03")
    assert exact.status == "EXACT" and exact.amount == Decimal("0.16")
    saturday = convert(ledger, "2026-03-28")
    assert saturday.status == "PREVIOUS" and saturday.quote.day == date(2026, 3, 27)
    holiday = convert(ledger, DAY)
    assert holiday.status == "PREVIOUS" and holiday.amount == Decimal("66.00")
    assert holiday.payload(DAY)["fx_age_days"] == 4
    assert convert(ledger, "2026-04-01").reason == "FX_RATE_TOO_OLD"
    assert convert(ledger, "2026-03-26").amount is None
    assert convert(ledger, "2026-04-04").reason == "FX_COVERAGE_INCOMPLETE"
    assert convert(ledger, DAY, currency="EUR").reason == "FX_UNSUPPORTED_CURRENCY"
    assert convert(ledger, DAY, value="0", known_at=CUT - timedelta(seconds=1)).amount is None
    assert convert(ledger, DAY, value="0", currency="BRL").amount == Decimal("0.00")


@pytest.mark.parametrize("ledger", ["legacy_audit"], indirect=True)
def test_failed_and_empty_acquisitions_have_different_states(fx):
    ledger, _ = fx
    client, failed = adapter([], [], status=503)
    with client:
        assert acquire_patrimonial_fx(
            ledger.sessions, failed, date(2026, 3, 25), date(2026, 3, 31), utc_clock=lambda: CUT,
        )["status"] == "FAILED"
    assert convert(ledger, DAY).reason == "FX_ACQUISITION_FAILED"
    assert convert(ledger, "2026-04-01").reason == "FX_COVERAGE_INCOMPLETE"
    assert convert(ledger, DAY, value="0").amount is None
    client, empty = adapter([], [])
    with client:
        assert acquire_patrimonial_fx(
            ledger.sessions, empty, date(2026, 3, 25), date(2026, 3, 31), utc_clock=lambda: CUT + timedelta(seconds=1),
        )["status"] == "EMPTY"
    assert convert(ledger, DAY, known_at=CUT + timedelta(seconds=2)).reason == "FX_NO_ELIGIBLE_RATE"


@pytest.mark.parametrize("ledger", ["legacy_audit"], indirect=True)
def test_mixed_assets_and_liabilities_with_immutable_attestation(fx):
    ledger, _ = fx
    client, provider = adapter([], [{"data": "31/03/2026", "valor": "5.0000"}])
    with client:
        acquire_patrimonial_fx(ledger.sessions, provider, date(2026, 3, 30), date(2026, 3, 31), utc_clock=lambda: CUT)
    cash = create(ledger, "CASH", "Caixa BRL")
    usd_asset = create(ledger, "INVESTMENT", "Ativo USD")
    custody = create(ledger, "INVESTMENT", "Custódia já incluída")
    debt = create(ledger, "LIABILITY", "Passivo USD")
    post(ledger, "/observations", observation(cash, "2500", "OUTSIDE"))
    post(ledger, "/observations", observation(usd_asset, "100", "OUTSIDE", currency="USD"))
    post(ledger, "/observations", observation(custody, "10000", "INCLUDED", currency="USD"))
    post(ledger, "/observations", observation(debt, "20", "LIABILITY", currency="USD"))
    attest(ledger)
    current = state(ledger)
    assert current["composition"]["gross_wealth"] == "3734.01"
    assert current["composition"]["net_wealth"] == "3634.01"
    assert current["composition"]["bank_availability"] == "2500.00"
    assert current["composition"]["investment_portfolio"]["amount"] == "734.01"
    audit = current["declarations"][0]["fx_evidence"]
    assert {row["subject_id"] for row in audit} == {usd_asset, debt}
    assert {row["fx_rate"] for row in audit} == {"5.0000"}
    assert {row["fx_series"] for row in audit} == {"1"}
    assert ledger.client.get("/api/v1/dashboard/wealth?month=2026-03", headers=ledger.headers).json()["net_wealth"] == "3634.01"
    history = ledger.client.get(f"{ROOT}/history?window=ALL", headers=ledger.headers).json()["series"]
    assert history[-1]["net_wealth"] == "3634.01" and history[1]["coverage"] == "UNAVAILABLE"

    revised_at = CUT + timedelta(days=1)
    client, revised = adapter([], [{"data": "31/03/2026", "valor": "5.1000"}])
    with client:
        assert acquire_patrimonial_fx(
            ledger.sessions, revised, date(2026, 3, 30), date(2026, 3, 31), utc_clock=lambda: revised_at,
        )["status"] == "SUCCESS"
    refreshed = state(ledger)
    assert refreshed["composition"]["net_wealth"] is None
    assert refreshed["composition"]["recognized_liabilities"] == "102.00"
    assert refreshed["declarations"][0]["fx_evidence"] == audit
    assert convert(ledger, DAY, known_at=CUT).quote.version == 1
    assert convert(ledger, DAY, known_at=revised_at).quote.version == 2
    attest(ledger, revision=1)
    assert state(ledger)["composition"]["net_wealth"] == "3642.01"


@pytest.mark.parametrize("ledger", ["legacy_audit"], indirect=True)
def test_migrated_evidence_is_append_only_and_downgrade_preserves_base(fx):
    ledger, config = fx
    assert sqlite3.sqlite_version == "3.54.1"
    with ledger.sessions() as db:
        assert db.execute(text("PRAGMA integrity_check")).scalar_one() == "ok"
        assert not list(db.execute(text("PRAGMA foreign_key_check")))
    command.downgrade(config, "73c9a2f1e6b4")
    assert state(ledger)["available"] is True
    command.upgrade(config, TARGET)
    client, provider = adapter([], [{"data": "31/03/2026", "valor": "5.0000"}])
    with client:
        acquire_patrimonial_fx(ledger.sessions, provider, date(2026, 3, 30), date(2026, 3, 31), utc_clock=lambda: CUT)
    with ledger.sessions() as db, pytest.raises(IntegrityError, match="append-only"):
        db.execute(text("DELETE FROM patrimonial_fx_acquisitions"))
    with pytest.raises(RuntimeError, match="discard historical FX"):
        command.downgrade(config, "73c9a2f1e6b4")

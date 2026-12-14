from datetime import datetime
from decimal import Decimal

import pytest

from backend.domain.enums.provider_type import ProviderType
from backend.infrastructure.persistence.models.sync_log import SyncLogModel, SyncStatus
from backend.infrastructure.persistence.models.wealth.asset import AssetModel
from backend.infrastructure.persistence.models.wealth.portfolio_snapshot import PortfolioSnapshotModel
from backend.infrastructure.persistence.models.wealth.position_snapshot import PositionSnapshotModel
from test_local_ledger_restore import OWNER, apply_pierre_revision, ledger


def install_patrimonial_schema(ledger):
    with ledger.sessions.kw["bind"].begin() as connection:
        for module in (
            "a1b2c3d4e5f6_wealth_phase1",
            "08aabd3f3f30_add_current_value_to_position_snapshots",
            "3040122bee4b_add_portfolio_snapshots",
            "b7e2d1a4c9f3_remove_invalid_position_snapshots_account_fk",
        ):
            apply_pierre_revision(connection, module)


def seed_patrimonial_history(ledger):
    imported_at = datetime(2026, 4, 10, 12)
    with ledger.sessions.begin() as db:
        db.add(AssetModel(id="asset-a", ticker="TSTE11", asset_class="FII",
                          currency="BRL", source="MYPROFIT", is_active=1))
        db.flush()
        db.add_all([
            PositionSnapshotModel(id=position_id, account_id=scope, asset_id="asset-a",
                                  reference_date=day, quantity=Decimal(quantity),
                                  current_value=Decimal("50.50"), source_type="MYPROFIT_ATIVOS",
                                  run_id="snapshot-run")
            for position_id, scope, day, quantity in (
                ("a-current", "escopo-a", "2026-03-31", "0.00000023"),
                ("b-current", "escopo-b", "2026-03-31", "2"),
                ("a-previous", "escopo-a", "2026-01-31", "3"),
            )
        ])
        db.add_all([
            PortfolioSnapshotModel(account_id="escopo-a", reference_month="2026-01",
                                   patrimonio=Decimal("600.25"), compras=None, vendas=Decimal("0"),
                                   source_type="MYPROFIT_EVOLUCAO", run_id="portfolio-run",
                                   updated_at=datetime(2026, 1, 20)),
            PortfolioSnapshotModel(account_id="escopo-a", reference_month="2026-03",
                                   patrimonio=Decimal("734.01"), compras=Decimal("100"),
                                   source_type="MYPROFIT_EVOLUCAO", run_id="portfolio-run",
                                   updated_at=datetime(2026, 3, 20)),
            SyncLogModel(id="portfolio-run", user_id=str(OWNER), provider=ProviderType.MYPROFIT_EVOLUCAO,
                         status=SyncStatus.SUCCESS, start_time=datetime(2026, 1, 20)),
            SyncLogModel(id="snapshot-run", user_id=str(OWNER), provider=ProviderType.MYPROFIT_ATIVOS,
                         status=SyncStatus.SUCCESS, start_time=imported_at, end_time=imported_at,
                         inserted=1, updated=2,
                         provider_metadata={"source_type": "MYPROFIT_ATIVOS",
                                            "confirmation": {"account_id": "escopo-a", "reference_date": "2026-03-31"},
                                            "report": {"rows_invalid": 1},
                                            "staging_rows": [{"synthetic": True}] * 4}),
        ])


@pytest.mark.parametrize("ledger", ["legacy_audit"], indirect=True)
def test_position_history_and_import_reference_keep_distinct_identities(ledger):
    install_patrimonial_schema(ledger)
    seed_patrimonial_history(ledger)
    path = "/api/v1/governance/positions"
    ids = []
    for offset in range(2):
        response = ledger.client.get(path, params={"limit": 1, "offset": offset}, headers=ledger.headers)
        assert response.status_code == 200, response.text
        page = response.json()
        assert page["total"] == 2
        ids.append(page["data"][0]["id"])
    assert ids == ["a-current", "a-previous"]
    response = ledger.client.get(path, params={"snapshot_date": "2026-03-31"}, headers=ledger.headers)
    assert response.status_code == 200, response.text
    date_slice = response.json()
    assert date_slice["total"] == 1
    assert {item["account_id"] for item in date_slice["data"]} == {"escopo-a"}
    assert ledger.client.get(path, params={"account_id": "escopo-b"}, headers=ledger.headers).status_code == 403
    for resource in ("/api/v1/governance/data/evolution", "/api/v1/governance/dividends"):
        assert ledger.client.get(resource, params={"account_id": "escopo-b"},
                                 headers=ledger.headers).status_code == 403
    blocked_write = ledger.client.put("/api/v1/governance/positions/TSTE11/2026-03-31",
                                      params={"account_id": "escopo-a"},
                                      json={"quantidade": "NaN"}, headers=ledger.headers)
    assert blocked_write.status_code == 403
    assert blocked_write.json()["detail"]["code"] == "POSITION_WRITE_NOT_GOVERNED"
    with ledger.sessions() as db:
        assert db.get(PositionSnapshotModel, "a-current").quantity == Decimal("0.00000023")
    assert date_slice["data"][0]["preco_medio"] is None
    assert date_slice["data"][0]["quantidade"] == 0.00000023
    evidence = ledger.client.get("/api/v1/governance/imports/snapshot-run", headers=ledger.headers)
    assert evidence.status_code == 200, evidence.text
    assert evidence.json()["reference_date"] == "2026-03-31"
    assert evidence.json()["started_at"].startswith("2026-04-10")
    assert evidence.json()["account_id"] == "escopo-a"
    assert evidence.json()["rows_inserted"] == 1
    assert evidence.json()["rows_updated"] == 2
    assert evidence.json()["rows_failed"] == 1


@pytest.mark.parametrize("ledger", ["legacy_audit"], indirect=True)
def test_migrated_portfolio_history_preserves_gaps_zero_and_scope(ledger):
    install_patrimonial_schema(ledger)
    summary_path = "/api/v1/investments/evolution/summary"
    history_path = "/api/v1/investments/evolution/history"
    empty = ledger.client.get(summary_path, headers=ledger.headers)
    assert empty.status_code == 200
    assert empty.json()["current_wealth"] is None and empty.json()["reference_month"] is None
    assert empty.json()["yield_on_cost_pct"] is None

    seed_patrimonial_history(ledger)
    summary = ledger.client.get(summary_path, headers=ledger.headers)
    assert summary.status_code == 200
    assert summary.json()["reference_month"] == "2026-03"
    assert summary.json()["current_wealth"] == 734.01
    assert summary.json()["accumulated_return_pct"] is None
    assert summary.json()["yield_on_cost_pct"] is None
    history = ledger.client.get(history_path, headers=ledger.headers).json()
    assert [point["month"] for point in history] == ["2026-01", "2026-03"]
    assert history[0]["compras_value"] is None
    assert history[0]["vendas_value"] == 0
    assert history[0]["rentabilidade_mensal_pct"] is None
    with ledger.sessions.begin() as db:
        db.get(PortfolioSnapshotModel, ("escopo-a", "2026-01")).compras = Decimal("100")
        for month in ("2026-01", "2026-03"):
            snapshot = db.get(PortfolioSnapshotModel, ("escopo-a", month))
            snapshot.vendas = Decimal("0")
            snapshot.proventos = Decimal("0")
    complete = ledger.client.get(summary_path, headers=ledger.headers)
    assert complete.status_code == 200
    assert complete.json()["yield_on_cost_pct"] == 0

    with ledger.sessions.begin() as db:
        db.add(PortfolioSnapshotModel(account_id="escopo-b", reference_month="2026-02",
                                      patrimonio=Decimal("500")))
    for path in (summary_path, history_path):
        assert ledger.client.get(path, headers=ledger.headers).status_code == 409
    response = ledger.client.get(history_path, params={"account_id": "escopo-b"}, headers=ledger.headers)
    assert response.status_code == 200
    assert [point["patrimonio_value"] for point in response.json()] == [500]


@pytest.mark.parametrize("ledger", ["legacy_audit"], indirect=True)
def test_dashboard_wealth_keeps_exact_owned_portfolio_separate_from_unknown_totals(ledger):
    install_patrimonial_schema(ledger)
    seed_patrimonial_history(ledger)
    endpoint = "/api/v1/dashboard/wealth"
    res = ledger.client.get(endpoint, headers=ledger.headers, params={"month": "2026-02"})
    assert res.status_code == 200, res.text
    assert res.headers["cache-control"] == "no-store"
    assert res.json() == {
        "coverage": "PARTIAL",
        "investment_portfolio": {"amount": "600.25", "currency": "BRL",
                                 "reference_month": "2026-01", "source": "MYPROFIT_EVOLUCAO"},
        "bank_availability": None, "recognized_liabilities": None, "gross_wealth": None, "net_wealth": None,
    }
    invalid = ledger.client.get(endpoint, headers=ledger.headers, params={"month": "2026-15"})
    assert invalid.status_code == 422
    past = ledger.client.get(endpoint, headers=ledger.headers, params={"month": "2025-12"})
    assert past.json()["investment_portfolio"] is None
    with ledger.sessions.begin() as db:
        db.get(SyncLogModel, "portfolio-run").user_id = "00000000-0000-0000-0000-000000009102"
    denied = ledger.client.get(endpoint, headers=ledger.headers, params={"month": "2026-03"})
    assert denied.status_code == 200
    assert denied.json()["coverage"] == "UNAVAILABLE"
    assert denied.json()["investment_portfolio"] is None

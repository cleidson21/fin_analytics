"""Focused regressions for the independent financial backend review."""

import pytest
from time import perf_counter
from sqlalchemy import text

from scripts.certify_local_ledger import issue_certificate
from backend.application.services.local_ledger_scope import inventory, verify_runtime_scope
from test_local_ledger_restore import ledger


def test_history_capability_and_account_name_are_distinct(ledger):
    with ledger.sessions() as db:
        ledger.save_cert(issue_certificate(db, ledger.review, days=30,
                                           capabilities={"read"}))
    detail = ledger.client.get("/api/v1/governance/transactions/pierre/existing",
                               headers=ledger.headers)
    assert detail.status_code == 200
    assert detail.json()["history"] == []
    assert detail.json()["raw"]["account_name"] == "Reviewed A"
    for path in (
        "/api/v1/governance/transactions/pierre/existing/history",
        "/api/v1/governance/audit-log",
        "/api/v1/categories/own/example/history",
        "/api/v1/recurring-expenses/example/history",
    ):
        assert ledger.client.get(path, headers=ledger.headers).status_code == 403


@pytest.mark.parametrize("stored_date", ["2026-01-15", "2026-01-15 10:00:00", "2026-01-15T10:00:00"])
def test_governance_date_bounds_include_supported_sqlite_text_forms(ledger, stored_date):
    with ledger.sessions.begin() as db:
        db.execute(text("UPDATE transactions SET date=:day WHERE provider='pierre' AND external_id='existing'"),
                   {"day": stored_date})
    params = {"start_date": "2026-01-15", "end_date": "2026-01-15"}
    page = ledger.client.get("/api/v1/governance/transactions", params=params,
                             headers=ledger.headers)
    summary = ledger.client.get("/api/v1/governance/summary", params=params,
                                headers=ledger.headers)
    assert page.status_code == summary.status_code == 200
    assert page.json()["total"] == 1
    assert summary.json()["classified_count"] == 1


def test_invalid_dates_and_dashboard_months_are_rejected(ledger):
    for path in ("/api/v1/governance/transactions", "/api/v1/governance/summary"):
        assert ledger.client.get(path, params={"start_date": "2026-02-20", "end_date": "2026-02-01"},
                                 headers=ledger.headers).status_code == 422
        assert ledger.client.get(path, params={"start_date": "bad"},
                                 headers=ledger.headers).status_code == 422
        assert ledger.client.get(path, params={"end_date": "9999-12-31"},
                                 headers=ledger.headers).status_code == 200
    for path in ("summary-v2", "pacing-v2", "heatmap", "categories"):
        for month in ("abc", "2026-00", "2026-13", "0000-01"):
            assert ledger.client.get(f"/api/v1/dashboard/{path}", params={"month": month},
                                     headers=ledger.headers).status_code == 422


def test_dashboard_distinguishes_absence_pending_and_zero(ledger):
    path = "/api/v1/dashboard/summary-v2"
    empty = ledger.client.get(path, params={"month": "2026-02"}, headers=ledger.headers)
    assert empty.status_code == 200
    assert empty.json()["despesas"]["current"] is None
    assert empty.json()["coverage"]["current"]["state"] == "NO_CLASSIFIED_RECORDS"
    with ledger.sessions.begin() as db:
        db.execute(text("INSERT INTO transactions(provider,external_id,account_provider,account_external_id,"
                        "description,amount,currency,date,status,type,manual_transaction,governance_status) "
                        "VALUES('pierre','pending-feb','pierre','account-a','synthetic',1,'BRL',"
                        "'2026-02-15','POSTED','DEBIT',0,'PENDING')"))
    pending = ledger.client.get(path, params={"month": "2026-02"}, headers=ledger.headers).json()
    assert pending["despesas"]["current"] is None
    assert pending["coverage"]["current"]["pending_count"] == 1
    assert pending["coverage"]["current"]["state"] == "CLASSIFICATION_PENDING"


def test_category_counts_follow_effective_composite_identity(ledger):
    with ledger.sessions.begin() as db:
        db.execute(text("INSERT INTO categories(provider,name) VALUES('pierre','New category')"))
        db.execute(text("INSERT INTO categories(provider,name) VALUES('PIERRE','New category')"))
        db.execute(text("UPDATE transactions SET custom_category_provider='pierre', "
                        "custom_category_name='New category' WHERE external_id='existing'"))
    response = ledger.client.get("/api/v1/categories", headers=ledger.headers)
    assert response.status_code == 200
    counts = {(row["provider"], row["name"]): row["transaction_count"]
              for row in response.json()}
    assert counts[("pierre", "Existing category")] == 0
    assert counts[("pierre", "New category")] == 1
    assert counts[("PIERRE", "New category")] == 0


def test_runtime_scope_preserves_offline_invariants_without_digest(ledger, monkeypatch):
    import backend.application.services.local_ledger_scope as local_scope
    with ledger.sessions() as db:
        db.execute(text("INSERT INTO transactions(provider,external_id,account_provider,account_external_id,"
                        "description,amount,currency,date,status,type,manual_transaction,governance_status) "
                        "VALUES('pierre',:id,'pierre','account-a','synthetic',1,'BRL',"
                        "'2026-01-15','POSTED','DEBIT',0,'PENDING')"),
                   [{"id": f"bench-{index}"} for index in range(500)])
        started = perf_counter()
        for _ in range(5):
            inventory(db)
        offline_seconds = perf_counter() - started
        started = perf_counter()
        for _ in range(5):
            verify_runtime_scope(db, ledger.cert)
        runtime_seconds = perf_counter() - started
        print(f"runtime_scope_500_rows_5_calls={runtime_seconds:.6f}s offline_inventory={offline_seconds:.6f}s")
        assert inventory(db)["legacy_identity_digest"]
        monkeypatch.setattr(local_scope, "canonical", lambda *_: pytest.fail("runtime digest constructed"))
        verify_runtime_scope(db, ledger.cert)
        db.execute(text("INSERT INTO transactions(provider,external_id,account_provider,account_external_id,"
                        "description,amount,currency,date,status,type,manual_transaction,governance_status) VALUES"
                        "('PIERRE','existing','pierre','account-a','duplicate',1,'BRL',"
                        "'2026-01-15','POSTED','DEBIT',0,'PENDING')"))
        with pytest.raises(local_scope.LedgerScopeDenied):
            verify_runtime_scope(db, ledger.cert)
        db.rollback()


def test_runtime_scope_rejects_account_name_drift(ledger):
    from backend.application.services.local_ledger_scope import LedgerScopeDenied

    with ledger.sessions() as db:
        db.execute(text("UPDATE accounts SET name='uncertified' "
                        "WHERE provider='pierre' AND external_id='account-a'"))
        with pytest.raises(LedgerScopeDenied):
            verify_runtime_scope(db, ledger.cert)
        db.rollback()

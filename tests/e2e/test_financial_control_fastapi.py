"""Real HTTP smoke against an owned, migrated synthetic FastAPI child process."""
from __future__ import annotations

from pathlib import Path
import socket
import subprocess
import sys
import time

import httpx


def _free_port() -> int:
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        return listener.getsockname()[1]


def test_financial_control_http_journey(tmp_path: Path):
    port = _free_port()
    log_path = tmp_path / "synthetic-fastapi.log"
    with log_path.open("w", encoding="utf-8") as log:
        process = subprocess.Popen(
            [sys.executable, "-m", "tests.e2e.financial_control_fastapi", "--port", str(port)],
            cwd=Path(__file__).resolve().parents[2], stdout=log, stderr=subprocess.STDOUT,
        )
        try:
            with httpx.Client(base_url=f"http://127.0.0.1:{port}", timeout=3) as client:
                deadline = time.monotonic() + 75
                while time.monotonic() < deadline:
                    if process.poll() is not None:
                        raise AssertionError("Synthetic FastAPI exited before readiness: " +
                                             log_path.read_text(encoding="utf-8")[-1800:])
                    try:
                        if client.get("/openapi.json").status_code == 200:
                            break
                    except httpx.TransportError:
                        time.sleep(0.25)
                else:
                    raise AssertionError("Synthetic FastAPI did not become ready")

                headers = {"Origin": "http://127.0.0.1:3100",
                           "Access-Control-Request-Method": "GET",
                           "Access-Control-Request-Headers": "authorization"}
                preflight = client.options("/api/v1/governance/transactions", headers=headers)
                assert preflight.status_code == 200
                assert preflight.headers["access-control-allow-origin"] == headers["Origin"]
                assert client.get("/api/v1/governance/transactions?view=operational").status_code == 401
                assert client.get("/api/v1/investments/portfolio-readiness").status_code == 401
                assert client.get("/api/v1/investments/owned-assets").status_code == 401
                assert client.get("/api/v1/market/assets/B3/PETR4").status_code == 401
                assert client.get("/api/v1/governance/pending-actions").status_code == 401

                login = client.post("/api/v1/auth/login", json={
                    "email": "financial-control@example.test", "password": "Synthetic-Only-2026!"})
                assert login.status_code == 200
                client.headers["Authorization"] = "Bearer " + login.json()["access_token"]

                transactions = client.get("/api/v1/governance/transactions", params={
                    "view": "operational", "page_size": 2})
                assert transactions.status_code == 200
                assert transactions.json()["total"] == 30 and len(transactions.json()["items"]) == 2
                assert "raw" not in transactions.json()["items"][0]
                assert all(isinstance(item["original_amount"], str)
                           for item in transactions.json()["items"])

                budget = client.get(f"/api/v1/budget/monthly/{time.strftime('%Y-%m')}")
                assert budget.status_code == 200
                assert client.get("/api/v1/budget/monthly/categories").status_code == 200

                recurring = client.get("/api/v1/recurring-expenses", params={
                    "include_occurrences": "false"})
                assert recurring.status_code == 200
                candidates = recurring.json()["candidates"]
                assert len(candidates) == 1 and "occurrences" not in candidates[0]
                evidence = client.get(f"/api/v1/recurring-expenses/{candidates[0]['candidate_id']}/occurrences")
                assert evidence.status_code == 200 and evidence.json()["occurrence_count"] == 3

                observed = client.get("/api/v1/pierre/installments/observed")
                assert observed.status_code == 200
                assert observed.json()["total"] == 27
                assert observed.json()["items"][0]["original_amount"] == "31.25"
                assert observed.json()["items"][0]["account_name"] == "Synthetic account"
                assert observed.json()["purchase_grouping_available"] is False
                assert observed.json()["future_obligations_available"] is False
                assert observed.json()["filtered_summary"]["metadata_coverage"]["denominator"] == 27
                assert client.get("/api/v1/pierre/installments/observed", params={
                    "q": "observed", "metadata_status": "COMPLETE"}).json()["total"] == 1
                second_page = client.get("/api/v1/pierre/installments/observed", params={
                    "page": 2, "page_size": 1})
                assert second_page.status_code == 200
                assert second_page.json()["total"] == 27
                assert second_page.json()["items"][0]["external_id"] != observed.json()["items"][0]["external_id"]
                assert client.get("/api/v1/pierre/installments/observed", params={
                    "metadata_status": "INCOMPLETE"}).json()["total"] == 1
                assert client.get("/api/v1/pierre/installments").status_code == 403

                readiness = client.get("/api/v1/investments/portfolio-readiness")
                assert readiness.status_code == 200
                assert readiness.json()["state"] == "EVIDENCE_REQUIRED"
                assert readiness.json()["aggregate_observation"]["value_brl"] == "1000.00"
                assert readiness.json()["positions"]["value_present_count"] == 1
                assert readiness.json()["certified_position_total_brl"] is None
                assert readiness.json()["certified_composition_available"] is False
                assets = client.get("/api/v1/investments/owned-assets")
                assert assets.status_code == 200
                assert assets.json()["state"] == "OBSERVED_NOT_CERTIFIED"
                assert len(assets.json()["items"]) == 2
                asset_id = next(item["identity"]["asset_id"] for item in assets.json()["items"]
                                if item["identity"]["reported_symbol"] == "SYNTHETIC3")
                detail = client.get(f"/api/v1/investments/owned-assets/{asset_id}")
                assert detail.status_code == 200
                assert detail.json()["position"]["reported_current_value"] == "250.00"
                assert detail.json()["position"]["native_currency"] is None
                product = next(item for item in assets.json()["items"]
                               if item["identity"]["kind"] == "PRODUCT_WITHOUT_CERTIFIED_TICKER")
                product_detail = client.get(f"/api/v1/investments/owned-assets/{product['identity']['asset_id']}")
                assert product_detail.status_code == 200
                assert product_detail.json()["identity"]["reported_symbol"] is None
                assert product_detail.json()["position"]["reported_current_value"] is None
                assert client.get("/api/v1/investments/owned-assets/not-an-id").status_code == 422
                assert client.get("/api/v1/investments/evolution/history", params={
                    "account_id": "foreign-account"}).status_code == 403
                assert client.get("/api/v1/investments/dividends/history", params={
                    "account_id": "foreign-account"}).status_code == 403
                legacy_asset = client.get("/api/v1/investments/asset/SYNTHETIC3?include_market=false")
                assert legacy_asset.status_code == 200
                assert legacy_asset.json()["dividends"]["items"] == []
                assert legacy_asset.json()["position"]["valor_atual"] is None
                assert legacy_asset.json()["position"]["reported_current_value"] == "250.00"
                assert client.get("/api/v1/investments/dashboard/allocation").status_code == 409
                public = client.get("/api/v1/market/assets/B3/PETR4")
                assert public.status_code == 200
                assert public.json()["history"]["observed_sessions"] == 3
                assert public.json()["history"]["freshness"] == "UNKNOWN"
                assert public.json()["private_position"]["state"] == "NOT_INCLUDED"
                assert client.get("/api/v1/market/assets/B3/KNCR11").status_code == 404
                pending = client.get("/api/v1/governance/pending-actions?page_size=1")
                assert pending.status_code == 200 and pending.json()["total"] == 1
                assert pending.json()["items"][0]["run_id"] == "synthetic-review-run"
                assert "foreign-review-run" not in str(pending.json())
                assert "staging_rows" not in str(pending.json())
                assert client.get("/api/v1/investments/desired-allocation").json()["state"] == "NOT_DEFINED"
                assert client.get("/api/v1/monitor/rules").json() == {"state": "AVAILABLE", "rules": []}
        finally:
            # Only the child process created above is stopped; no shared port
            # or another agent's launcher is inspected or terminated.
            if process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait(timeout=10)

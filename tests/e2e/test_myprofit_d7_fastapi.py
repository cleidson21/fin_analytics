"""D7 HTTP journey through actual FastAPI and disposable official migrations."""
from __future__ import annotations

from datetime import date
import os
from pathlib import Path
import subprocess
import sys
import time

import httpx

from tests.e2e.test_financial_control_fastapi import _free_port


def test_observed_baseline_http_is_explicit_and_persistent(tmp_path: Path):
    port = _free_port()
    log_path = tmp_path / "synthetic-d7-api.log"
    allowed_env = {key: value for key, value in os.environ.items() if key.upper() in {
        "PATH", "SYSTEMROOT", "WINDIR", "TEMP", "TMP", "TMPDIR", "USERPROFILE", "APPDATA", "LOCALAPPDATA",
    }}
    allowed_env["FIN_E2E_SCHEMA_REVISION"] = "d7a4b8c2e610"
    with log_path.open("w", encoding="utf-8") as log:
        process = subprocess.Popen(
            [sys.executable, "-m", "tests.e2e.financial_control_fastapi", "--port", str(port)],
            cwd=Path(__file__).resolve().parents[2], env=allowed_env,
            stdout=log, stderr=subprocess.STDOUT,
        )
        try:
            with httpx.Client(base_url=f"http://127.0.0.1:{port}", timeout=10) as client:
                deadline = time.monotonic() + 90
                while time.monotonic() < deadline:
                    if process.poll() is not None:
                        raise AssertionError("Synthetic D7 API exited: " +
                                             log_path.read_text(encoding="utf-8")[-1800:])
                    try:
                        if client.get("/openapi.json").status_code == 200:
                            break
                    except httpx.TransportError:
                        time.sleep(0.25)
                else:
                    raise AssertionError("Synthetic D7 API unavailable")
                path = "/api/v1/governance/imports"
                assert client.post(path + "/foreign/observed-baseline/preview").status_code == 401
                login = client.post("/api/v1/auth/login", json={
                    "email": "financial-control@example.test", "password": "Synthetic-Only-2026!"})
                assert login.status_code == 200
                client.headers["Authorization"] = "Bearer " + login.json()["access_token"]
                month = ("Jan", "Fev", "Mar", "Abr", "Mai", "Jun", "Jul", "Ago", "Set", "Out", "Nov", "Dez")[
                    date.today().month - 1]
                csv = f"Data;Patrimônio\n{month}-{date.today().year};R$ 1200,00\n".encode()
                uploaded = client.post(path + "/upload", data={
                    "source_type": "MYPROFIT_EVOLUCAO"}, files={
                    "file": ("synthetic-evolution.csv", csv, "text/csv")})
                assert uploaded.status_code == 200, uploaded.text
                run = uploaded.json()["run_id"]
                ordinary = client.post(f"{path}/{run}/preview", json={"account_id": "synthetic-portfolio"})
                assert ordinary.status_code == 200
                assert ordinary.json()["state"] == "BLOCKED"
                assert ordinary.json()["source_evidence_state"] == "D7_EVIDENCE_BINDING_REQUIRED"
                form = {"account_id": "synthetic-portfolio", "export_scope": "Carteira sintética",
                        "presentation_currency": "BRL", "reason": "Nova base observada sintética"}
                endpoint = f"{path}/{run}/observed-baseline"
                before = client.get("/api/v1/investments/portfolio-readiness").json()
                preview = client.post(endpoint + "/preview", data=form,
                                      files={"file": ("original.csv", csv, "text/csv")})
                assert preview.status_code == 200, preview.text
                assert preview.json()["state"] == "READY"
                assert preview.json()["authority"] == "SOURCE_OBSERVED"
                assert preview.json()["effects"][0]["before"]["patrimonio"] == "1000.00"
                assert preview.json()["effects"][0]["after"]["patrimonio"] == "1200.00"
                assert client.get("/api/v1/investments/portfolio-readiness").json() == before
                digest = preview.json()["digest"]
                stale = client.post(endpoint + "/confirm", data={**form,
                    "expected_digest": "0" * 64, "acknowledge_no_equivalence": "true"},
                    files={"file": ("original.csv", csv, "text/csv")})
                assert stale.status_code == 409
                assert stale.json()["detail"]["code"] == "D7_BASELINE_PREVIEW_STALE"
                missing_ack = client.post(endpoint + "/confirm", data={**form, "expected_digest": digest},
                    files={"file": ("original.csv", csv, "text/csv")})
                assert missing_ack.status_code == 422
                confirmed = client.post(endpoint + "/confirm", data={**form,
                    "expected_digest": digest, "acknowledge_no_equivalence": "true"},
                    files={"file": ("original.csv", csv, "text/csv")})
                assert confirmed.status_code == 200, confirmed.text
                assert confirmed.json()["state"] == "CONFIRMED"
                assert client.get("/api/v1/investments/portfolio-readiness").json()[
                    "aggregate_observation"]["value_brl"] == "1200.00"
                repeated = client.post(endpoint + "/confirm", data={**form,
                    "expected_digest": digest, "acknowledge_no_equivalence": "true"},
                    files={"file": ("original.csv", csv, "text/csv")})
                assert repeated.status_code == 200 and repeated.json()["already_confirmed"] is True
        finally:
            if process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait(timeout=10)

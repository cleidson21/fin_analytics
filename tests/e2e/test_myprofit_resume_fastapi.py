"""Real FastAPI, disposable SQLite and synthetic source files for staging recovery."""
from __future__ import annotations

from pathlib import Path
import socket
import subprocess
import sys
import time

import httpx


def _free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def test_explicit_resume_preserves_staging_and_financial_idempotency(tmp_path: Path):
    port = _free_port()
    log_path = tmp_path / "synthetic-resume-fastapi.log"
    with log_path.open("w", encoding="utf-8") as log_file:
        child = subprocess.Popen(
            [sys.executable, "-m", "tests.e2e.financial_control_fastapi", "--port", str(port)],
            cwd=Path(__file__).resolve().parents[2], stdout=log_file, stderr=subprocess.STDOUT,
        )
        try:
            with httpx.Client(base_url=f"http://127.0.0.1:{port}", timeout=10) as client:
                deadline = time.monotonic() + 75
                while time.monotonic() < deadline:
                    if child.poll() is not None:
                        raise AssertionError("Synthetic FastAPI exited: " + log_path.read_text()[-1200:])
                    try:
                        if client.get("/openapi.json").status_code == 200:
                            break
                    except httpx.TransportError:
                        time.sleep(0.25)
                else:
                    raise AssertionError("Synthetic FastAPI did not become ready")

                assert client.post("/api/v1/governance/imports/not-owned/resume", json={
                    "expected_source_sha256": "a" * 64, "acknowledge_resume": True}).status_code == 401
                token = client.post("/api/v1/auth/login", json={
                    "email": "financial-control@example.test", "password": "Synthetic-Only-2026!"})
                assert token.status_code == 200
                client.headers["Authorization"] = "Bearer " + token.json()["access_token"]
                assert client.get("/api/v1/governance/imports/foreign-review-run").status_code == 404
                assert client.post("/api/v1/governance/imports/foreign-review-run/resume", json={
                    "expected_source_sha256": "a" * 64, "acknowledge_resume": True}).status_code == 404

                fixtures = (
                    ("MYPROFIT_EVOLUCAO", "Data;Patrimônio\nJan-2024;R$ 100,00\n"),
                    ("MYPROFIT_PROVENTOS", "Ativo;Recebido;Tipo;Data pgto.;Data COM;Valor por cota;Cotas\n"
                     "RESUME3;R$ 10,00;DIVIDENDO;15/01/2024;10/01/2024;R$ 1,00;10\n"
                     "Total;R$ 10,00;;;;;\n"),
                )
                for source_type, csv in fixtures:
                    uploaded = client.post("/api/v1/governance/imports/upload", data={"source_type": source_type},
                        files={"file": ("synthetic.csv", csv.encode(), "text/csv")})
                    assert uploaded.status_code == 200, uploaded.status_code
                    run_id = uploaded.json()["run_id"]
                    digest = uploaded.json()["source_sha256"]
                    path = f"/api/v1/governance/imports/{run_id}"
                    assert client.post(path + "/rollback").status_code == 200
                    detail = client.get(path)
                    assert detail.status_code == 200
                    assert detail.json()["status"] == "FAILED"
                    assert detail.json()["recovery"]["state"] == "AVAILABLE_FOR_EXPLICIT_RESUME"
                    assert detail.json()["recovery"]["reason"] == "RECORDED_CANCELLATION"
                    assert client.post(path + "/preview", json={
                        "account_id": "synthetic-portfolio"}).status_code == 409
                    assert client.post(path + "/resume", json={
                        "expected_source_sha256": digest, "acknowledge_resume": False}).status_code == 422
                    assert client.post(path + "/resume", json={
                        "expected_source_sha256": "b" * 64, "acknowledge_resume": True}).status_code == 409
                    resumed = client.post(path + "/resume", json={
                        "expected_source_sha256": digest, "acknowledge_resume": True})
                    assert resumed.status_code == 200
                    assert resumed.json()["already_resumed"] is False
                    repeated = client.post(path + "/resume", json={
                        "expected_source_sha256": digest, "acknowledge_resume": True})
                    assert repeated.status_code == 200 and repeated.json()["already_resumed"] is True
                    assessed = client.post(path + "/preview", json={"account_id": "synthetic-portfolio"})
                    assert assessed.status_code == 200 and assessed.json()["state"] == "READY"
                    confirmed = client.post(path + "/confirm", json={"account_id": "synthetic-portfolio"})
                    assert confirmed.status_code == 200
                    assert client.get(path).json()["status"] == "SUCCESS"
                    assert client.post(path + "/rollback").status_code == 409
                    assert client.post(path + "/resume", json={
                        "expected_source_sha256": digest, "acknowledge_resume": True}).status_code == 409
                    same = client.post("/api/v1/governance/imports/upload", data={"source_type": source_type},
                        files={"file": ("synthetic.csv", csv.encode(), "text/csv")})
                    assert same.status_code == 200
                    same_preview = client.post(f"/api/v1/governance/imports/{same.json()['run_id']}/preview",
                                               json={"account_id": "synthetic-portfolio"})
                    assert same_preview.status_code == 200
                    assert same_preview.json()["new"] == 0 and same_preview.json()["conflicts"] == 0
        finally:
            child.terminate()
            try:
                child.wait(timeout=10)
            except subprocess.TimeoutExpired:
                child.kill()
                child.wait(timeout=5)

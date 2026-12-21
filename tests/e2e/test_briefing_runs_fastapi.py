"""Actual FastAPI briefing HTTP flow on migrated, disposable SQLite."""
from datetime import date
import os
from pathlib import Path
import subprocess
import sys
import time

import httpx

from tests.e2e.test_financial_control_fastapi import _free_port


def test_persistent_briefing_http_with_official_migration(tmp_path: Path):
    port = _free_port()
    env = {key: value for key, value in os.environ.items() if key.upper() in {
        "PATH", "SYSTEMROOT", "WINDIR", "TEMP", "TMP", "TMPDIR", "USERPROFILE", "APPDATA", "LOCALAPPDATA",
    }}
    env["FIN_E2E_SCHEMA_REVISION"] = "e4b6a2c9d713"
    log_path = tmp_path / "synthetic-briefings-api.log"
    with log_path.open("w", encoding="utf-8") as log:
        process = subprocess.Popen(
            [sys.executable, "-m", "tests.e2e.financial_control_fastapi", "--port", str(port)],
            cwd=Path(__file__).resolve().parents[2], env=env,
            stdout=log, stderr=subprocess.STDOUT,
        )
        try:
            with httpx.Client(base_url=f"http://127.0.0.1:{port}", timeout=15) as client:
                deadline = time.monotonic() + 90
                while time.monotonic() < deadline:
                    if process.poll() is not None:
                        raise AssertionError("Synthetic API exited: " + log_path.read_text(encoding="utf-8")[-1200:])
                    try:
                        if client.get("/openapi.json").status_code == 200:
                            break
                    except httpx.TransportError:
                        time.sleep(0.25)
                else:
                    raise AssertionError("Synthetic API unavailable")
                route = "/api/v1/intelligence/briefings/runs"
                assert client.get(route).status_code == 401
                login = client.post("/api/v1/auth/login", json={
                    "email": "financial-control@example.test", "password": "Synthetic-Only-2026!"})
                assert login.status_code == 200, login.text
                client.headers["Authorization"] = "Bearer " + login.json()["access_token"]
                request = {"kind": "BUDGET", "month": date.today().strftime("%Y-%m"),
                           "idempotency_key": "synthetic-first"}
                first = client.post(route, json=request)
                assert first.status_code == 200, first.text
                assert first.json()["state"] == "SUCCEEDED"
                assert first.json()["briefing"]["llm_used"] is False
                replay = client.post(route, json=request)
                assert replay.status_code == 200 and replay.json()["run_id"] == first.json()["run_id"]
                refreshed = client.post(route, json={**request, "idempotency_key": "synthetic-second",
                                                     "force_refresh": True})
                assert refreshed.status_code == 200, refreshed.text
                assert refreshed.json()["attempt"] == 2
                history = client.get(route)
                assert history.status_code == 200 and history.json()["total"] == 2
                previous = client.get(route + "/" + first.json()["run_id"])
                assert previous.status_code == 200
                assert previous.json()["briefing"] == first.json()["briefing"]
        finally:
            if process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait(timeout=10)

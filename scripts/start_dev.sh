#!/usr/bin/env bash
# Local loopback launcher for an explicitly provisioned Python/SQLite runtime.
set -euo pipefail

project_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$project_root"
python_bin="${FINANALYTICS_PYTHON:-python3}"

"$python_bin" - <<'PY'
import sqlite3
import sys

if sqlite3.sqlite_version != "3.54.1":
    raise SystemExit("Approved SQLite 3.54.1 runtime required; no services started")
print(f"Preflight passed: Python {sys.version.split()[0]}, SQLite {sqlite3.sqlite_version}")
PY

if [[ "${1:-}" == "--preflight-only" ]]; then
  exit 0
fi

"$python_bin" - <<'PY'
import socket

for port in (8080, 3000):
    with socket.socket() as listener:
        try:
            listener.bind(("127.0.0.1", port))
        except OSError as error:
            raise SystemExit(f"Loopback port {port} is occupied; no services started") from error
PY

"$python_bin" -m uvicorn backend.main:app --host 127.0.0.1 --port 8080 &
backend_pid=$!
cleanup() {
  kill "$backend_pid" 2>/dev/null || true
  wait "$backend_pid" 2>/dev/null || true
}
trap cleanup EXIT INT TERM
cd frontend
npm run dev -- --hostname 127.0.0.1

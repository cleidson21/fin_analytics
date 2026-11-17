"""Exercise the Windows launcher without starting application services."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

import pytest


ROOT = Path(__file__).resolve().parents[2]
LAUNCHER = ROOT / "scripts" / "start_dev.ps1"
POWERSHELL = shutil.which("powershell.exe")
pytestmark = pytest.mark.skipif(os.name != "nt" or not POWERSHELL, reason="Windows PowerShell required")


def quote(value):
    return "'" + str(value).replace("'", "''") + "'"


@pytest.fixture
def runtime(tmp_path):
    # A stdlib-only venv redirector using the test interpreter's existing base.
    # No package installation, global Python change or operational file access.
    home = tmp_path / "Python with spaces"
    (home / "Scripts").mkdir(parents=True)
    executable = home / "Scripts" / "python.exe"
    shutil.copyfile(sys.executable, executable)
    (home / "pyvenv.cfg").write_text(
        f"home = {sys.base_prefix}\ninclude-system-site-packages = false\nversion = 3.14.0\n",
        encoding="utf-8",
    )
    customization = tmp_path / "probe-customization"
    customization.mkdir()
    environment = os.environ.copy()
    environment.update(FINANALYTICS_PYTHON=str(executable), PYTHONPATH=str(customization),
                       PYTHONDONTWRITEBYTECODE="1")
    return executable, customization, environment


def run_launcher(runtime, *, customization="", preflight=True, wrapper="", cwd=None):
    _, directory, environment = runtime
    guard = """import sys
def reject_network(event, args):
    if event in {'socket.connect', 'socket.getaddrinfo'}:
        raise RuntimeError('Network prohibited in launcher test')
sys.addaudithook(reject_network)
"""
    (directory / "sitecustomize.py").write_text(guard + customization, encoding="utf-8")
    command = wrapper + "\n& " + quote(LAUNCHER) + (" -PreflightOnly" if preflight else "")
    return subprocess.run(
        [POWERSHELL, "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-Command", command],
        cwd=cwd or ROOT, env=environment, capture_output=True, text=True, timeout=25,
    )


def output(result):
    return result.stdout + result.stderr


def test_override_with_spaces_passes_from_other_working_directory(runtime, tmp_path):
    result = run_launcher(runtime, cwd=tmp_path)
    assert result.returncode == 0, output(result)
    assert "Preflight passed" in result.stdout
    assert str(runtime[0]) in result.stdout
    assert "SQLite 3.54.1" in result.stdout
    assert "Starting FIN Analytics" not in output(result)


def test_default_uses_approved_relative_localappdata_location(runtime, tmp_path):
    executable, _, environment = runtime
    environment.pop("FINANALYTICS_PYTHON")
    local = tmp_path / "Local App Data"
    target = local / "FinAnalytics/runtimes/sqlite3541-py314-20261111T221135Z/env"
    shutil.copytree(executable.parent.parent, target)
    environment["LOCALAPPDATA"] = str(local)
    result = run_launcher(runtime)
    assert result.returncode == 0, output(result)
    assert str(target / "Scripts/python.exe") in result.stdout
    assert "Using interpreter override" not in result.stdout


@pytest.mark.parametrize("kind", ["missing", "not-executable"])
def test_invalid_override_never_falls_back_or_starts_services(runtime, tmp_path, kind):
    invalid = tmp_path / "invalid.exe"
    if kind == "not-executable":
        invalid.write_bytes(b"This is not an executable")
    runtime[2]["FINANALYTICS_PYTHON"] = str(invalid)
    result = run_launcher(runtime, preflight=False)
    assert result.returncode != 0
    assert ("Python interpreter not found" if kind == "missing" else "PYTHON_EXECUTION_FAILED") in output(result)
    assert "Starting FIN Analytics" not in output(result)


@pytest.mark.parametrize("customization,diagnostic", [
    ("import sqlite3\nsqlite3.sqlite_version = '3.50.4'\n", "module=3.50.4, connection=3.54.1"),
    ("import sqlite3\nsqlite3.connect = lambda *a: (_ for _ in ()).throw(OSError('private-canary'))\n", "SQLITE_PROBE_FAILED"),
    ("import sys\nsys.modules['sqlite3'] = None\n", "SQLITE_IMPORT_FAILED"),
    ("print('unexpected-private-canary')\n", "PYTHON_PROBE_INVALID"),
    ("import os\nos._exit(7)\n", "Exit code 7"),
    ("import sys\nsys.stderr.write('private-canary')\n", "PYTHON_PROBE_INVALID"),
    ("import json\njson.dumps = lambda value: '{\"format\": 1, \"status\": \"OK\"}'\n", "PYTHON_PROBE_INVALID"),
    ("import json\noriginal = json.dumps\ndef changed(value):\n    value['executable'] = 'another-python.exe'\n    return original(value)\njson.dumps = changed\n", "PYTHON_PROBE_INVALID"),
    ("import json\noriginal = json.dumps\ndef changed(value):\n    value['sqlite_connection'] = 'private-canary'\n    return original(value)\njson.dumps = changed\n", "PYTHON_PROBE_INVALID"),
    ("import atexit,os\natexit.register(lambda: os._exit(8))\n", "Exit code 8"),
])
def test_probe_failures_are_distinct_sanitized_and_fail_closed(runtime, customization, diagnostic):
    result = run_launcher(runtime, customization=customization, preflight=False)
    assert result.returncode != 0
    assert diagnostic in output(result), output(result)
    assert "private-canary" not in output(result)
    assert "Starting FIN Analytics" not in output(result)


def test_incompatible_version_reports_expected_and_detected(runtime):
    result = run_launcher(runtime, customization="import sqlite3\nsqlite3.sqlite_version = '3.50.4'\n")
    assert result.returncode != 0
    assert "Expected 3.54.1 exactly" in output(result)
    assert "module=3.50.4, connection=3.54.1" in output(result)


def test_backend_uses_validated_interpreter_and_repository_root(runtime, tmp_path):
    captured = tmp_path / "launch.json"
    wrapper = """
function Get-NetTCPConnection { return @() }
function Start-Process {
    param([switch]$NoNewWindow, [switch]$PassThru, $WorkingDirectory, $FilePath, $ArgumentList)
    @{ FilePath=$FilePath; WorkingDirectory=$WorkingDirectory; Arguments=$ArgumentList } |
        ConvertTo-Json | Set-Content -LiteralPath CAPTURE_PATH -Encoding UTF8
    throw 'EXPECTED_LAUNCH_CAPTURE'
}
""".replace("CAPTURE_PATH", quote(captured))
    result = run_launcher(runtime, preflight=False, wrapper=wrapper)
    assert "EXPECTED_LAUNCH_CAPTURE" in output(result)
    launch = json.loads(captured.read_text(encoding="utf-8-sig"))
    assert launch["FilePath"] == str(runtime[0])
    assert launch["WorkingDirectory"] == str(ROOT)
    assert launch["Arguments"] == ["-m", "uvicorn", "backend.main:app", "--host", "127.0.0.1", "--port", 8080]


def test_occupied_port_is_preserved_after_successful_preflight(runtime):
    wrapper = "function Get-NetTCPConnection { [pscustomobject]@{ LocalAddress='127.0.0.1'; LocalPort=8080; OwningProcess=0 } }"
    result = run_launcher(runtime, preflight=False, wrapper=wrapper)
    assert result.returncode != 0
    assert "Preflight passed" in result.stdout
    assert "Port 8080 is already in use" in result.stdout
    assert "Starting FIN Analytics" not in output(result)

#Requires -Version 5.1
<#
.SYNOPSIS
  Local Windows development launcher (backend + frontend).

.DESCRIPTION
  Backend uses the approved Python 3.14 runtime under %LOCALAPPDATA%, bound to
  127.0.0.1:8080 without --reload. The legacy .venv is never used automatically.
  Override the interpreter explicitly with the FINANALYTICS_PYTHON env var.
  -PreflightOnly verifies that interpreter and SQLite without starting services.
  If port 8080 already has a listener, the script aborts without touching it.
#>
param([switch]$PreflightOnly)

$ErrorActionPreference = 'Stop'

$ProjectRoot = Split-Path -Parent $PSScriptRoot
$BackendHost = '127.0.0.1'
$BackendPort = 8080
$MaintenanceLock = Join-Path $env:LOCALAPPDATA 'FinAnalytics\migration_maintenance.lock'
if (Test-Path -LiteralPath $MaintenanceLock) {
    [Console]::Error.WriteLine('Migration maintenance is active. No services started.')
    exit 1
}

# --- Interpreter resolution (no silent fallback to .venv) ---
if ($env:FINANALYTICS_PYTHON) {
    $PythonExe = $env:FINANALYTICS_PYTHON
    Write-Host "Using interpreter override FINANALYTICS_PYTHON: $PythonExe"
} else {
    $PythonExe = Join-Path $env:LOCALAPPDATA 'FinAnalytics\runtimes\sqlite3541-py314-20261111T221135Z\env\Scripts\python.exe'
}

if (-not (Test-Path -LiteralPath $PythonExe -PathType Leaf)) {
    [Console]::Error.WriteLine("Python interpreter not found: $PythonExe. Set FINANALYTICS_PYTHON to a valid python.exe (see README). No fallback to .venv is performed.")
    exit 1
}
$PythonExe = (Get-Item -LiteralPath $PythonExe).FullName

# Keep stdout, stderr and exit status separate, including on Windows PowerShell 5.1.
# Read from stdin so neither spaces in the executable path nor Python quoting
# can change the probe. Only an in-memory database is opened.
$probe = @'
import json
import sys

result = {"format": 1, "python": sys.version.split()[0], "executable": sys.executable}
try:
    import sqlite3
except Exception as error:
    result.update(status="SQLITE_IMPORT_FAILED", error_type=type(error).__name__)
    print(json.dumps(result))
    sys.exit(20)
try:
    with sqlite3.connect(":memory:") as connection:
        effective = connection.execute("select sqlite_version()").fetchone()[0]
    result.update(status="OK", sqlite_module=sqlite3.sqlite_version, sqlite_connection=effective)
except Exception as error:
    result.update(status="SQLITE_PROBE_FAILED", error_type=type(error).__name__)
    print(json.dumps(result))
    sys.exit(21)
print(json.dumps(result))
'@
$process = New-Object System.Diagnostics.Process
$process.StartInfo.FileName = $PythonExe
$process.StartInfo.Arguments = '-'
$process.StartInfo.WorkingDirectory = $ProjectRoot
$process.StartInfo.UseShellExecute = $false
$process.StartInfo.CreateNoWindow = $true
$process.StartInfo.RedirectStandardInput = $true
$process.StartInfo.RedirectStandardOutput = $true
$process.StartInfo.RedirectStandardError = $true
try {
    $null = $process.Start()
    $stdoutTask = $process.StandardOutput.ReadToEndAsync()
    $stderrTask = $process.StandardError.ReadToEndAsync()
    $process.StandardInput.Write($probe)
    $process.StandardInput.Close()
    if (-not $process.WaitForExit(10000)) {
        $process.Kill()
        throw 'Python preflight timed out.'
    }
    $probeExitCode = $process.ExitCode
    $stdout = $stdoutTask.GetAwaiter().GetResult()
    $stderr = $stderrTask.GetAwaiter().GetResult()
} catch {
    [Console]::Error.WriteLine("PYTHON_EXECUTION_FAILED: $PythonExe. Interpreter probe failed ($($_.Exception.GetType().Name)). No services started.")
    exit 1
} finally {
    $process.Dispose()
}

# Keep explicit overrides on the coordinated, WAL-reset-corrected SQLite runtime.
$ExpectedSQLiteVersion = '3.54.1'
try {
    $runtime = ConvertFrom-Json -InputObject $stdout -ErrorAction Stop
    if ($runtime.format -ne 1 -or $runtime.executable -isnot [string] -or
        $runtime.python -isnot [string] -or $runtime.status -notin @('OK', 'SQLITE_IMPORT_FAILED', 'SQLITE_PROBE_FAILED')) {
        throw 'Unexpected probe format.'
    }
} catch {
    [Console]::Error.WriteLine("PYTHON_PROBE_INVALID: Expected structured runtime output. Exit code $probeExitCode. No services started.")
    exit 1
}
if ($probeExitCode -ne 0 -or $runtime.status -ne 'OK') {
    [Console]::Error.WriteLine("PYTHON_PROBE_FAILED: $($runtime.status). Exit code $probeExitCode. SQLite expected $ExpectedSQLiteVersion. No services started.")
    exit 1
}
if (-not [string]::IsNullOrWhiteSpace($stderr) -or
    $runtime.sqlite_module -isnot [string] -or $runtime.sqlite_connection -isnot [string] -or
    $runtime.sqlite_module -notmatch '^\d+\.\d+\.\d+$' -or $runtime.sqlite_connection -notmatch '^\d+\.\d+\.\d+$' -or
    $runtime.python -notmatch '^\d+\.\d+\.\d+$' -or
    -not [string]::Equals($runtime.executable, $PythonExe, [StringComparison]::OrdinalIgnoreCase)) {
    [Console]::Error.WriteLine('PYTHON_PROBE_INVALID: Runtime identity, SQLite output or stderr could not be verified. No services started.')
    exit 1
}
$PythonVersion = $runtime.python
$SQLiteVersion = $runtime.sqlite_connection
if ($runtime.sqlite_module -ne $ExpectedSQLiteVersion -or $SQLiteVersion -ne $ExpectedSQLiteVersion) {
    [Console]::Error.WriteLine("SQLite version mismatch. Expected $ExpectedSQLiteVersion exactly; detected module=$($runtime.sqlite_module), connection=$SQLiteVersion. Interpreter: $PythonExe. Select the approved runtime described in README. No services started.")
    exit 1
}
Write-Host "Preflight passed. Interpreter: $PythonExe (Python $PythonVersion, SQLite $SQLiteVersion)"
if ($PreflightOnly) { return }
if (Test-Path -LiteralPath $MaintenanceLock) {
    [Console]::Error.WriteLine('Migration maintenance became active. No services started.')
    exit 1
}

# --- Duplicate-process protection (read-only check) ---
$listeners = @(Get-NetTCPConnection -LocalPort $BackendPort -State Listen -ErrorAction SilentlyContinue)
if ($listeners.Count -gt 0) {
    Write-Host "Port $BackendPort is already in use. Not starting another backend." -ForegroundColor Yellow
    foreach ($l in $listeners) {
        $proc = Get-Process -Id $l.OwningProcess -ErrorAction SilentlyContinue
        $name = if ($proc) { $proc.ProcessName } else { 'unknown' }
        Write-Host ("  Listener: {0}:{1} PID={2} Process={3}" -f $l.LocalAddress, $l.LocalPort, $l.OwningProcess, $name)
    }
    Write-Host "The listener is not assumed to be FinAnalytics and was not modified. Stop it manually if appropriate."
    exit 1
}

Write-Host "Starting FIN Analytics Dev Environment..."
Write-Host "Interpreter: $PythonExe ($PythonVersion, SQLite $SQLiteVersion)"

# --- Backend ---
$backend = Start-Process -WindowStyle Hidden -PassThru -WorkingDirectory $ProjectRoot -FilePath $PythonExe `
    -ArgumentList '-m', 'uvicorn', 'backend.main:app', '--host', $BackendHost, '--port', $BackendPort
$null = $backend.Handle   # cache handle so HasExited/ExitCode stay reliable (PS 5.1)
$backendStart = $backend.StartTime
Write-Host "Backend started: PID=$($backend.Id) at http://${BackendHost}:${BackendPort}"

# --- Frontend (Legacy Next.js); backend started here is stopped when it exits ---
try {
    Push-Location (Join-Path $ProjectRoot 'frontend')
    try {
        npm.cmd run dev -- --hostname 127.0.0.1
    } finally {
        Pop-Location
    }
} finally {
    # Cleanup is limited to the process tree created by this script: the PID is the
    # one returned by Start-Process, never a name- or port-derived PID.
    if ($backend.HasExited) {
        Write-Host "Backend process (PID=$($backend.Id)) already exited (exit code $($backend.ExitCode)). If the port is still busy, check it manually (see README)." -ForegroundColor Yellow
    } else {
        $current = Get-Process -Id $backend.Id -ErrorAction SilentlyContinue
        if (-not $current -or $current.StartTime -ne $backendStart) {
            [Console]::Error.WriteLine("PID $($backend.Id) no longer matches the backend started by this script; skipping cleanup.")
        } else {
            Write-Host "Stopping backend started by this script (PID=$($backend.Id), process tree)..."
            # /T also ends the child of the Windows venv python redirector.
            & taskkill.exe /PID $backend.Id /T /F | Out-Null
            if ($LASTEXITCODE -ne 0) {
                [Console]::Error.WriteLine("taskkill failed for PID $($backend.Id) (exit code $LASTEXITCODE). Verify and stop it manually (see README).")
            }
        }
    }
}

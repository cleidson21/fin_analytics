#Requires -Version 5.1
<#
.SYNOPSIS
  Fail-closed local SQLite migration window. Diagnostics are the default.
.DESCRIPTION
  -Apply requires an exact revision and explicit database path. It creates a
  private WAL-aware backup, restores it to a rehearsal copy, upgrades that
  copy, compares every pre-existing table, then upgrades only the origin.
  A maintenance marker prevents start_dev and backend.main from restarting.
  An unknown listener, worker, scheduler, supervisor or SQLite writer aborts.
  The marker is retained after an uncertain failure for manual recovery.
#>
param(
    [Parameter(Mandatory=$true)][string]$DatabasePath,
    [string]$Revision,
    [switch]$Apply,
    [switch]$RestartBackend,
    [int]$BackendPort = 8080,
    [int]$ServicePid = 0
)
$ErrorActionPreference = 'Stop'
$ProjectRoot = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$Db = (Resolve-Path -LiteralPath $DatabasePath).Path
$PythonExe = if ($env:FINANALYTICS_PYTHON) { $env:FINANALYTICS_PYTHON } else {
    Join-Path $env:LOCALAPPDATA 'FinAnalytics\runtimes\sqlite3541-py314-20261111T221135Z\env\Scripts\python.exe'
}
if (-not (Test-Path -LiteralPath $PythonExe -PathType Leaf)) { throw 'Approved Python interpreter unavailable.' }
$PythonExe = (Resolve-Path -LiteralPath $PythonExe).Path
$RuntimeRoot = (Split-Path (Split-Path (Split-Path $PythonExe -Parent) -Parent) -Parent) + [IO.Path]::DirectorySeparatorChar
$Helper = Join-Path $PSScriptRoot 'guarded_migration_db.py'
$PrivateRoot = Join-Path $env:LOCALAPPDATA 'FinAnalytics\migration_backups'
$Marker = Join-Path $env:LOCALAPPDATA 'FinAnalytics\migration_maintenance.lock'

function Invoke-DbTool([string]$Action, [string]$Path, [string]$Target = '', [string]$TargetRevision = '') {
    $arguments = @($Helper, $Action, '--db', $Path)
    if ($Target) { $arguments += @('--target', $Target) }
    if ($TargetRevision) { $arguments += @('--revision', $TargetRevision) }
    $output = & $PythonExe @arguments 2>&1
    if ($LASTEXITCODE -ne 0) { throw "Database $Action failed: $output" }
    return ($output | Out-String | ConvertFrom-Json)
}
function Get-Inventory {
    $processes = @(Get-CimInstance Win32_Process -ErrorAction Stop)
    $listeners = @(Get-NetTCPConnection -ErrorAction Stop | Where-Object {
        $_.LocalPort -eq $BackendPort -and $_.State -eq 'Listen'
    })
    $owners = @($listeners | Select-Object -ExpandProperty OwningProcess -Unique)
    $projectProcesses = @($processes | Where-Object {
        $_.CommandLine -and ($_.CommandLine.Contains($ProjectRoot) -or
            $_.CommandLine -match 'backend\.main:app|backend\.[A-Za-z_]+.*(worker|scheduler)')
    })
    return [pscustomobject]@{ Processes=$processes; Listeners=$listeners; Owners=$owners; Project=$projectProcesses }
}
function Test-PortClosed {
    foreach ($address in @('127.0.0.1', '::1')) {
        $client = New-Object System.Net.Sockets.TcpClient
        try {
            $pending = $client.BeginConnect($address, $BackendPort, $null, $null)
            if ($pending.AsyncWaitHandle.WaitOne(500) -and $client.Connected) { return $false }
        } catch { } finally { $client.Close() }
    }
    return $true
}
function Get-CommandFingerprint([string]$CommandLine) {
    $bytes = [System.Text.Encoding]::UTF8.GetBytes($CommandLine)
    $sha = [System.Security.Cryptography.SHA256]::Create()
    try { return ([BitConverter]::ToString($sha.ComputeHash($bytes))).Replace('-', '').ToLowerInvariant() }
    finally { $sha.Dispose() }
}

$initial = Get-Inventory
$report = [ordered]@{
    mode = if ($Apply) { 'APPLY' } else { 'DRY_RUN' }
    database = $Db
    backend_port = $BackendPort
    listeners = @($initial.Listeners | ForEach-Object { "{0}:{1} PID={2}" -f $_.LocalAddress, $_.LocalPort, $_.OwningProcess })
    project_processes = @($initial.Project | ForEach-Object {
        "PID=$($_.ProcessId) PPID=$($_.ParentProcessId) EXE=$($_.ExecutablePath) CMD_SHA256=$(Get-CommandFingerprint $_.CommandLine)"
    })
    marker_present = Test-Path -LiteralPath $Marker
}
$report | ConvertTo-Json -Depth 4
if (-not $Apply) { return }
if (-not $Revision -or $Revision -notmatch '^[0-9a-f]{12}$') { throw 'An exact authorized Alembic revision is required.' }
if (Test-Path -LiteralPath $Marker) { throw 'Another maintenance window is active; aborting.' }
if ($ServicePid -and $ServicePid -notin $initial.Owners) { throw 'Provided service PID is not a backend listener owner.' }

# Only the process explicitly selected by its listening PID may be stopped;
# an unrecognized listener or detached project worker is a hard stop.
if ($initial.Owners.Count -gt 1) { throw 'Multiple listener owners; identity cannot be proven.' }
if ($initial.Owners.Count -gt 0 -and -not $ServicePid) { throw 'Pass the verified backend listener PID explicitly.' }
$descendants = @()
$serviceRootPid = $ServicePid
if ($ServicePid) {
    $service = @($initial.Processes | Where-Object ProcessId -eq $ServicePid)[0]
    if (-not $service -or $service.CommandLine -notmatch 'backend\.main:app') { throw 'Listener is not the expected backend.' }
    $ancestor = @($initial.Processes | Where-Object ProcessId -eq $service.ParentProcessId)[0]
    $venvChild = $ancestor -and $ancestor.CommandLine -eq $service.CommandLine -and
        $ancestor.ExecutablePath -and $ancestor.ExecutablePath.StartsWith($RuntimeRoot, [StringComparison]::OrdinalIgnoreCase)
    if ($venvChild) {
        $serviceRootPid = $ancestor.ProcessId
    } elseif (-not $service.ExecutablePath -or
        -not $service.ExecutablePath.StartsWith($RuntimeRoot, [StringComparison]::OrdinalIgnoreCase)) {
        throw 'Listener does not use this installation runtime or its verified venv child.'
    }
    $frontier = @($serviceRootPid)
    while ($frontier.Count -gt 0) {
        $children = @($initial.Processes | Where-Object { $_.ParentProcessId -in $frontier })
        $descendants += $children
        $frontier = @($children | Select-Object -ExpandProperty ProcessId)
    }
    foreach ($child in $descendants) {
        $consoleHelper = $child.ParentProcessId -eq $serviceRootPid -and
            $child.ExecutablePath -eq (Join-Path $env:WINDIR 'System32\conhost.exe')
        if ($consoleHelper) { continue }
        $runtimeChild = $child.ExecutablePath -and
            $child.ExecutablePath.StartsWith($RuntimeRoot, [StringComparison]::OrdinalIgnoreCase)
        $venvLauncherChild = $child.ParentProcessId -eq $serviceRootPid -and
            $child.ProcessId -eq $ServicePid -and $child.CommandLine -eq $service.CommandLine
        if (-not ($runtimeChild -or $venvLauncherChild)) {
            throw "Unrecognized child process PID=$($child.ProcessId); aborting."
        }
    }
}
$descendantIds = @($descendants | Select-Object -ExpandProperty ProcessId)
$other = @($initial.Project | Where-Object { $_.ProcessId -ne $serviceRootPid -and
    $_.ProcessId -notin $descendantIds -and
    $_.CommandLine -match 'backend\.main:app|worker|scheduler|alembic|start_dev' })
if ($other.Count -gt 0) { throw 'Project worker, scheduler, supervisor or migration process remains active.' }

$null = New-Item -ItemType Directory -Path (Split-Path $Marker) -Force
$markerStream = [System.IO.File]::Open($Marker, [System.IO.FileMode]::CreateNew,
    [System.IO.FileAccess]::Write, [System.IO.FileShare]::Read)
$safeRelease = $false
try {
    if ($ServicePid) {
        [array]::Reverse($descendants)
        foreach ($child in $descendants) {
            if ($child.ExecutablePath -eq (Join-Path $env:WINDIR 'System32\conhost.exe')) { continue }
            Stop-Process -Id $child.ProcessId -ErrorAction Stop
        }
        Stop-Process -Id $serviceRootPid -ErrorAction Stop
        Start-Sleep -Milliseconds 500
    }
    $afterStop = Get-Inventory
    if ($afterStop.Owners.Count -gt 0 -or -not (Test-PortClosed) -or
        @($afterStop.Project | Where-Object { $_.CommandLine -match 'backend\.main:app|worker|scheduler|alembic' }).Count -gt 0) {
        throw 'Write suspension could not be proven; migration aborted.'
    }
    $null = Invoke-DbTool 'exclusive' $Db
    $before = Invoke-DbTool 'snapshot' $Db
    if ($before.integrity -ne 'ok' -or @($before.foreign_key_violations).Count -gt 0) { throw 'Origin integrity failed.' }
    $null = Invoke-DbTool 'chain' $Db '' $Revision
    $session = Join-Path $PrivateRoot ([DateTime]::UtcNow.ToString('yyyyMMddTHHmmssZ') + '-' + [guid]::NewGuid().ToString('N'))
    $null = New-Item -ItemType Directory -Path $session -Force
    $backupPath = Join-Path $session 'before.db'
    $backup = Invoke-DbTool 'backup' $Db $backupPath
    $restoredPath = Join-Path $session 'rehearsal.db'
    $null = Invoke-DbTool 'backup' $backupPath $restoredPath
    $rehearsed = Invoke-DbTool 'upgrade' $restoredPath '' $Revision
    $null = Invoke-DbTool 'compare' $backupPath $restoredPath
    $null = Invoke-DbTool 'exclusive' $Db
    $still = Get-Inventory
    if ($still.Owners.Count -gt 0 -or -not (Test-PortClosed)) { throw 'Backend restarted during rehearsal; origin untouched.' }
    $result = Invoke-DbTool 'upgrade' $Db '' $Revision
    $null = Invoke-DbTool 'compare' $backupPath $Db
    [pscustomobject]@{ status='VERIFIED'; revision=$Revision; backup=$backupPath;
        backup_sha256=$backup.sha256; before=$before.schema; after=$result.schema } | ConvertTo-Json
    $safeRelease = $true
} finally {
    $markerStream.Dispose()
    if ($safeRelease) { Remove-Item -LiteralPath $Marker -ErrorAction Stop }
    else { Write-Warning "Maintenance marker retained for recovery: $Marker" }
}
if ($safeRelease -and $RestartBackend) {
    $backend = Start-Process -WindowStyle Hidden -PassThru -WorkingDirectory $ProjectRoot `
        -FilePath $PythonExe -ArgumentList @('-m','uvicorn','backend.main:app','--host','127.0.0.1','--port',$BackendPort)
    try {
        $ready = $false
        for ($attempt = 0; $attempt -lt 20; $attempt++) {
            Start-Sleep -Milliseconds 500
            if ($backend.HasExited) { throw 'Backend exited before readiness.' }
            try {
                $response = Invoke-WebRequest -Uri "http://127.0.0.1:$BackendPort/openapi.json" -TimeoutSec 2
                if ($response.StatusCode -eq 200) { $ready = $true; break }
            } catch { }
        }
        if (-not $ready) { throw 'Backend readiness timed out.' }
    } catch { throw "Migration verified, but backend restart failed; check PID $($backend.Id) and retained backup $backupPath" }
    "backend_restarted_pid=$($backend.Id)"
}

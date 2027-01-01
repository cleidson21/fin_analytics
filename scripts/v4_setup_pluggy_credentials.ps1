<#
.SYNOPSIS
    Configura privadamente Client ID e Client Secret do Pluggy Passport no cofre DPAPI do Windows.
.DESCRIPTION
    Lê o Client Secret via Read-Host -AsSecureString (sem eco na tela e sem histórico) e envia via
    stdin para o gravador DPAPI em %LOCALAPPDATA%\FinAnalytics\v4\credentials\pluggy_credentials.dpapi.json.
    Nenhum segredo passa por argumentos, variáveis de ambiente, .env ou saída do terminal.
#>
$ErrorActionPreference = 'Stop'

$RepoRoot = Split-Path -Parent $PSScriptRoot
$PythonExe = Join-Path $RepoRoot '.venv\Scripts\python.exe'
if (-not (Test-Path $PythonExe)) {
    throw "Ambiente virtual Python não encontrado em $PythonExe."
}

if (-not $env:V4_PLUGGY_OWNER_ID) { throw "Use o assistente autorizado do piloto V4." }
$ClientId = (Read-Host 'Client ID do Pluggy Passport (UUID)').Trim()
$SecureSecret = Read-Host 'Client Secret do Pluggy Passport (entrada oculta)' -AsSecureString
$ExpiresAt = (Read-Host 'Data de expiração opcional (YYYY-MM-DD ou Enter para ignorar)').Trim()

$Bstr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($SecureSecret)
try {
    $PlainSecret = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($Bstr)
    $PayloadObj = @{
        client_id     = $ClientId
        client_secret = $PlainSecret
        expires_at    = if ($ExpiresAt) { "${ExpiresAt}T23:59:59Z" } else { $null }
    }
    $JsonPayload = $PayloadObj | ConvertTo-Json -Compress
    $Result = $JsonPayload | & $PythonExe -I -B (Join-Path $RepoRoot 'backend\domains\v4_ledger\pluggy_credentials.py') --stdin
    if ($LASTEXITCODE -ne 0) {
        throw "Falha ao gravar credenciais no cofre DPAPI."
    }
    Write-Output "Cofre DPAPI do titular configurado."
}
finally {
    if ($Bstr -ne [IntPtr]::Zero) {
        [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($Bstr)
    }
    $SecureSecret.Dispose()
    $PayloadObj = $null
    $PlainSecret = $null
    $JsonPayload = $null
}

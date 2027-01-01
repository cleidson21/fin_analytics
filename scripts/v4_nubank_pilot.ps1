#Requires -Version 7.0
[CmdletBinding()]
param([switch]$Check)

$ErrorActionPreference = 'Stop'
$RepoRoot = Split-Path -Parent $PSScriptRoot
$Python = Join-Path $RepoRoot '.venv\Scripts\python.exe'
$Bootstrap = Join-Path $PSScriptRoot 'v4_pilot_owner.py'
$Frontend = Join-Path $RepoRoot 'frontend'
$Node = (Get-Command node -CommandType Application).Source
$Next = Join-Path $Frontend 'node_modules\next\dist\bin\next'

foreach ($Required in @($Python, $Bootstrap, $Next)) {
    if (-not (Test-Path -LiteralPath $Required -PathType Leaf)) { throw 'Dependência local da V4 indisponível.' }
}
if (Get-NetTCPConnection -State Listen -LocalPort 3101,8101 -ErrorAction SilentlyContinue) {
    throw 'Porta 3101 ou 8101 em uso. Nenhum serviço foi iniciado.'
}
if ($Check) {
    Write-Output 'V4_PILOT_PREFLIGHT_OK'
    return
}

if ((Read-Host 'Após a autorização operacional, digite AUTORIZO PILOTO NUBANK V4') -cne 'AUTORIZO PILOTO NUBANK V4') {
    Write-Output 'Piloto encerrado antes da configuração.'
    return
}

$Item = (Read-Host 'Item ID Nubank compartilhado no Pluggy Passport').Trim()
$ParsedItem = [Guid]::Empty
if (-not [Guid]::TryParseExact($Item, 'D', [ref]$ParsedItem)) { throw 'Item ID deve ser um UUID de 36 caracteres.' }
$Mail = Read-Host 'E-mail do titular local V4'
$Password = Read-Host 'Senha local V4 (mínimo de 12 caracteres)' -AsSecureString
$Names = @(
    'JWT_SECRET', 'ENVIRONMENT', 'PLUGGY_LIVE_READ_ENABLED', 'V4_PLUGGY_OWNER_ID',
    'V4_PLUGGY_ITEM_ID', 'V4_CORS_ORIGINS', 'NEXT_PUBLIC_API_URL', 'NEXT_TELEMETRY_DISABLED'
)
$Previous = @{}
foreach ($Name in $Names) { $Previous[$Name] = [Environment]::GetEnvironmentVariable($Name, 'Process') }

$Grant = $null
$Server = $null
$Web = $null
$ReviewTemp = $null
$Link = $null
try {
    $env:ENVIRONMENT = 'production'
    $env:PLUGGY_LIVE_READ_ENABLED = 'false'
    $env:JWT_SECRET = [Convert]::ToBase64String([Security.Cryptography.RandomNumberGenerator]::GetBytes(48))
    $env:V4_CORS_ORIGINS = 'http://127.0.0.1:3101'
    $env:NEXT_PUBLIC_API_URL = 'http://127.0.0.1:8101/api/v1'
    $env:NEXT_TELEMETRY_DISABLED = '1'
    $Bstr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($Password)
    try {
        $PrivateInput = @{
            email = $Mail
            password = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($Bstr)
        } | ConvertTo-Json -Compress
        $Prepared = $PrivateInput | & $Python -I -B $Bootstrap prepare
        if ($LASTEXITCODE -ne 0) { throw 'Falha ao preparar o banco ou verificar o titular V4.' }
        $Grant = $Prepared | ConvertFrom-Json
    } finally {
        [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($Bstr)
        $PrivateInput = $null
        $Password.Dispose()
    }
    $env:V4_PLUGGY_OWNER_ID = $Grant.owner_id
    $env:V4_PLUGGY_ITEM_ID = $ParsedItem.ToString('D')

    & (Join-Path $PSScriptRoot 'v4_setup_pluggy_credentials.ps1')

    $ReviewTemp = [IO.Directory]::CreateTempSubdirectory('fin-v4-pilot-ui-').FullName
    foreach ($Name in @('src','public','package.json','tsconfig.json','next-env.d.ts','postcss.config.mjs','next.config.ts')) {
        $Source = Join-Path $Frontend $Name
        if (Test-Path -LiteralPath $Source) {
            Copy-Item -LiteralPath $Source -Destination $ReviewTemp -Recurse
        }
    }
    $Link = Join-Path $ReviewTemp 'node_modules'
    $null = New-Item -ItemType Junction -Path $Link -Target (Join-Path $Frontend 'node_modules')

    $env:PLUGGY_LIVE_READ_ENABLED = 'true'
    $Server = Start-Process -FilePath $Python -ArgumentList @('-I','-B',('"{0}"' -f $Bootstrap),'serve') -WindowStyle Hidden -PassThru
    # The frontend receives only its public URL. Both servers bind to loopback.
    $env:PLUGGY_LIVE_READ_ENABLED = 'false'
    $env:V4_PLUGGY_OWNER_ID = ''
    $env:V4_PLUGGY_ITEM_ID = ''
    $env:JWT_SECRET = ''
    $Web = Start-Process -FilePath $Node -ArgumentList @(('"{0}"' -f (Join-Path $Link 'next\dist\bin\next')),'dev','-H','127.0.0.1','-p','3101','--webpack') -WorkingDirectory $ReviewTemp -WindowStyle Hidden -PassThru

    $Deadline = [DateTimeOffset]::UtcNow.AddSeconds(60)
    do {
        if ($Server.HasExited -or $Web.HasExited) { throw 'Falha na inicialização V4.' }
        $Listening = @(Get-NetTCPConnection -State Listen -LocalPort 3101,8101 -ErrorAction SilentlyContinue | Select-Object -ExpandProperty LocalPort -Unique)
        if ($Listening.Count -eq 2) { break }
        Start-Sleep -Milliseconds 300
    } while ([DateTimeOffset]::UtcNow -lt $Deadline)
    if ($Listening.Count -ne 2) { throw 'V4 não iniciou nas duas portas reservadas.' }
    Write-Output 'Abra http://127.0.0.1:3101/login?next=/v4/ledger e entre com o titular local.'
    Write-Output 'Em Configurar Pluggy, informe o mesmo item Nubank. Registre e clique em Sincronizar Pluggy.'
    $null = Read-Host 'Pressione Enter para finalizar a sessão e desligar LIVE_READ'
} finally {
    foreach ($Process in @($Web, $Server)) {
        if ($null -ne $Process -and -not $Process.HasExited) {
            $Process.Kill($true)
            $null = $Process.WaitForExit(8000)
        }
    }
    if ($null -ne $Grant) {
        $null = & $Python -I -B $Bootstrap close $Grant.authorization_id
        if ($LASTEXITCODE -ne 0) { Write-Warning 'A autorização local temporária vence em até duas horas.' }
    }
    foreach ($Name in $Names) { [Environment]::SetEnvironmentVariable($Name, $Previous[$Name], 'Process') }
    if ($ReviewTemp -and (Test-Path -LiteralPath $ReviewTemp)) {
        $TempFolder = Get-Item -LiteralPath $ReviewTemp -Force
        $Full = [IO.Path]::GetFullPath((Resolve-Path -LiteralPath $ReviewTemp).Path)
        $TempRoot = [IO.Path]::GetTempPath().TrimEnd('\')
        if (($TempFolder.Attributes -band [IO.FileAttributes]::ReparsePoint) -or
            (Split-Path -Parent $Full) -ine $TempRoot -or (Split-Path -Leaf $Full) -notlike 'fin-v4-pilot-ui-*') {
            throw 'Pasta temporária do frontend não corresponde ao diretório criado pelo piloto.'
        }
        if ($Link -and (Test-Path -LiteralPath $Link)) {
            if ((Get-Item -LiteralPath $Link).LinkType -ne 'Junction') { throw 'Vínculo de dependências inesperado.' }
            [IO.Directory]::Delete($Link)
        }
        Remove-Item -LiteralPath $Full -Recurse -Force
    }
}

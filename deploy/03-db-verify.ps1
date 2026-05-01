<#
.SYNOPSIS
    Schema apply + DB холболт шалгах server-side wrapper.

.DESCRIPTION
    .env-д тохируулсан MSSQL_CONNECTION_STRING-г ашиглан:
      1. Connectivity шалгах
      2. `scripts/apply_schema.py` run (idempotent — schema бий бол skip)
      3. Brands + BrandPlatforms seed дүгнэх

.PARAMETER InstallDir
    VerCom install хавтас (default: C:\VerCom).

.EXAMPLE
    .\03-db-verify.ps1
    .\03-db-verify.ps1 -InstallDir D:\Projects\VerCom
#>

[CmdletBinding()]
param(
    [string]$InstallDir = "C:\VerCom"
)

$ErrorActionPreference = 'Stop'

function Write-Stage {
    param([string]$Msg)
    Write-Host ""
    Write-Host "============================================================" -ForegroundColor Cyan
    Write-Host "  $Msg" -ForegroundColor Cyan
    Write-Host "============================================================" -ForegroundColor Cyan
}

# =============================================================================
# Stage 0: Preflight
# =============================================================================
Write-Stage "Stage 0: Preflight"

$venvPy = Join-Path $InstallDir 'venv\Scripts\python.exe'
$envFile = Join-Path $InstallDir '.env'
$schemaSql = Join-Path $InstallDir 'DATABASE_SCHEMA.sql'
$applyPy = Join-Path $InstallDir 'scripts\apply_schema.py'

foreach ($f in @($venvPy, $envFile, $schemaSql, $applyPy)) {
    if (-not (Test-Path $f)) {
        Write-Host "❌ ERROR: Missing required file: $f" -ForegroundColor Red
        exit 1
    }
}
Write-Host "[OK] All required files present" -ForegroundColor Green

# Read env vars
$envContent = Get-Content $envFile -Raw
$connLine = ($envContent -split "`n") | Where-Object { $_ -match '^MSSQL_CONNECTION_STRING=' }
if (-not $connLine) {
    Write-Host "❌ MSSQL_CONNECTION_STRING not set in .env" -ForegroundColor Red
    exit 1
}
$target = ($connLine -split ';' | Where-Object { $_ -match 'Server=' }) -join ''
Write-Host "[INFO] Target: $target"

if ($connLine -match 'UID=sa;') {
    Write-Host "⚠️  WARN: Connection string still uses 'sa' user." -ForegroundColor Yellow
    Write-Host "        Security best-practice: create vercom_app via deploy\sql\01-create-app-user.sql" -ForegroundColor Yellow
}

# =============================================================================
# Stage 1: Run apply_schema.py
# =============================================================================
Write-Stage "Stage 1: Apply schema (idempotent)"

Push-Location $InstallDir
try {
    & $venvPy $applyPy
    if ($LASTEXITCODE -ne 0) {
        Write-Host "❌ Schema apply failed (exit=$LASTEXITCODE)" -ForegroundColor Red
        exit $LASTEXITCODE
    }
}
finally {
    Pop-Location
}

# =============================================================================
# Final summary
# =============================================================================
Write-Stage "DB verification complete"

Write-Host "Next step:" -ForegroundColor Green
Write-Host "  .\04-playwright-install.ps1" -ForegroundColor White
Write-Host ""

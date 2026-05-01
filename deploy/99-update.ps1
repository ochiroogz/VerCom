<#
.SYNOPSIS
    Server PC-д код шинэчлэх helper.

.DESCRIPTION
    Git pull + (хэрэв requirements өөрчлөгдсөн бол) pip install + regression test.
    Admin эрх шаардахгүй.

.PARAMETER InstallDir
    VerCom install directory (default: C:\VerCom)

.PARAMETER SkipTests
    Regression test-ийг алгасах.

.PARAMETER SkipPip
    requirements.txt install-ийг алгасах.

.EXAMPLE
    .\99-update.ps1
    .\99-update.ps1 -SkipTests

.NOTES
    Weekly maintenance cron-ээс эсвэл гараар ажиллуулна.
#>

[CmdletBinding()]
param(
    [string]$InstallDir = "C:\VerCom",
    [switch]$SkipTests,
    [switch]$SkipPip
)

$ErrorActionPreference = 'Stop'

function Write-Stage {
    param([string]$Msg)
    Write-Host ""
    Write-Host "========================================" -ForegroundColor Cyan
    Write-Host "  $Msg" -ForegroundColor Cyan
    Write-Host "========================================" -ForegroundColor Cyan
}

$venvPy = Join-Path $InstallDir 'venv\Scripts\python.exe'
$venvPip = Join-Path $InstallDir 'venv\Scripts\pip.exe'
$reqFile = Join-Path $InstallDir 'requirements.txt'

foreach ($f in @($venvPy, $reqFile)) {
    if (-not (Test-Path $f)) {
        Write-Host "❌ ERROR: Missing: $f" -ForegroundColor Red
        exit 1
    }
}

Push-Location $InstallDir
try {
    Write-Stage "Git pull"
    $reqHashBefore = (Get-FileHash $reqFile -Algorithm SHA256).Hash
    git fetch --all --prune
    $aheadBehind = git rev-list --left-right --count HEAD...origin/main
    Write-Host "[INFO] HEAD vs origin/main: $aheadBehind"
    git pull --ff-only
    $reqHashAfter = (Get-FileHash $reqFile -Algorithm SHA256).Hash
    Write-Host "[OK] Git synced" -ForegroundColor Green

    if (-not $SkipPip) {
        if ($reqHashBefore -ne $reqHashAfter) {
            Write-Stage "requirements.txt changed — updating"
            & $venvPip install --quiet -r $reqFile
            Write-Host "[OK] Dependencies updated" -ForegroundColor Green
        }
        else {
            Write-Host "[SKIP] requirements.txt unchanged" -ForegroundColor Yellow
        }
    }

    if (-not $SkipTests) {
        Write-Stage "Regression test (pytest)"
        & $venvPy -m pytest tests/ --tb=short -q
        if ($LASTEXITCODE -ne 0) {
            Write-Host "❌ TESTS FAILED — хуучин хувилбарт rollback хийх боломжтой:" -ForegroundColor Red
            Write-Host "   git reset --hard HEAD~1" -ForegroundColor Yellow
            exit 1
        }
        Write-Host "[OK] All tests pass" -ForegroundColor Green
    }
}
finally {
    Pop-Location
}

Write-Stage "Update complete"
Write-Host "WTS tasks автоматаар шинэ код авна (Python launch бүрэн новь)." -ForegroundColor Green
Write-Host ""

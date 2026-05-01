<#
.SYNOPSIS
    Playwright + Patchright chromium suulгах server-side.

.DESCRIPTION
    AblyScraper-т хэрэгтэй full Chromium browser-г server дээр суулгана.
    Approximately 200MB download total.

.PARAMETER InstallDir
    VerCom install хавтас.

.EXAMPLE
    .\04-playwright-install.ps1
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

Write-Stage "Playwright browser install"

$venvDir = Join-Path $InstallDir 'venv'
$venvPlaywright = Join-Path $venvDir 'Scripts\playwright.exe'
$venvPatchright = Join-Path $venvDir 'Scripts\patchright.exe'

foreach ($exe in @($venvPlaywright, $venvPatchright)) {
    if (-not (Test-Path $exe)) {
        Write-Host "❌ ERROR: Not found: $exe" -ForegroundColor Red
        Write-Host "   Run 02-clone-and-venv.ps1 first." -ForegroundColor Yellow
        exit 1
    }
}

Write-Host "[INSTALL] playwright chromium..." -ForegroundColor Green
& $venvPlaywright install chromium
if ($LASTEXITCODE -ne 0) {
    Write-Host "❌ playwright install failed" -ForegroundColor Red
    exit 1
}
Write-Host "[OK] Playwright chromium installed" -ForegroundColor Green

Write-Host "[INSTALL] patchright chromium..." -ForegroundColor Green
& $venvPatchright install chromium
if ($LASTEXITCODE -ne 0) {
    Write-Host "⚠️  WARN: patchright install failed — playwright fallback хэрэглэнэ" -ForegroundColor Yellow
}
else {
    Write-Host "[OK] Patchright chromium installed" -ForegroundColor Green
}

# Browsers list
$browsersDir = Join-Path $env:LOCALAPPDATA 'ms-playwright'
if (Test-Path $browsersDir) {
    Write-Host ""
    Write-Host "Installed browsers:" -ForegroundColor Cyan
    Get-ChildItem $browsersDir -Directory | Select-Object -ExpandProperty Name | ForEach-Object {
        Write-Host "  - $_" -ForegroundColor White
    }
}

# =============================================================================
# Sanity test — launch browser (headless, 2 sec)
# =============================================================================
Write-Stage "Launch test"

$venvPy = Join-Path $venvDir 'Scripts\python.exe'
$testScript = @'
import sys
try:
    from patchright.sync_api import sync_playwright
    with sync_playwright() as pw:
        b = pw.chromium.launch(headless=True)
        page = b.new_page()
        page.goto("about:blank")
        title = page.title()
        b.close()
        print(f"[OK] Browser launched successfully (title='{title}')")
except Exception as e:
    print(f"[FAIL] {type(e).__name__}: {e}")
    sys.exit(1)
'@
$testScript | & $venvPy -

if ($LASTEXITCODE -ne 0) {
    Write-Host "❌ Browser launch test failed" -ForegroundColor Red
    exit 1
}

Write-Stage "Playwright setup complete"
Write-Host "Next step:" -ForegroundColor Green
Write-Host "  .\05-wts-register.ps1 -InstallDir C:\VerCom" -ForegroundColor White
Write-Host ""

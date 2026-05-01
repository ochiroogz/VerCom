<#
.SYNOPSIS
    VerCom repo-г server-д clone + Python venv + dependency install.

.DESCRIPTION
    01-server-bootstrap.ps1-ийн дараа ажиллана. Админ эрх шаардахгүй.
    
    Алхам:
      1. Install хавтсыг үүсгэх (default: C:\VerCom)
      2. GitHub repo-г HTTPS + PAT-аар clone (эсвэл .zip-ээс extract)
      3. Python venv үүсгэх
      4. pip install -r requirements.txt

.PARAMETER RepoUrl
    GitHub repo HTTPS URL. Жишээ: https://github.com/USER/VerCom.git
    
.PARAMETER GitHubPAT
    Personal Access Token (private repo clone-д хэрэгтэй).
    Environment variable-аас авсан бол хоосон үлдээ.
    Жишээ: ghp_xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx

.PARAMETER InstallDir
    Clone хийх хавтас (default: C:\VerCom).

.PARAMETER Force
    Хэрэв хавтас бий бол устгаад дахин clone хийх.

.EXAMPLE
    # Environment variable-аас PAT уншиж clone:
    $env:GITHUB_PAT = 'ghp_xxx'
    .\02-clone-and-venv.ps1 -RepoUrl 'https://github.com/USER/VerCom.git'

.EXAMPLE
    # Parameter-ээр шууд:
    .\02-clone-and-venv.ps1 -RepoUrl 'https://github.com/USER/VerCom.git' -GitHubPAT 'ghp_xxx'

.NOTES
    Re-run safe — venv, installed packages idempotent. Harin -Force-ээс гадуур
    clone-г хайж байвал "already exists" warning өгнө.
#>

[CmdletBinding()]
param(
    [Parameter(Mandatory=$true)]
    [string]$RepoUrl,
    
    [string]$GitHubPAT = $env:GITHUB_PAT,
    
    [string]$InstallDir = "C:\VerCom",
    
    [switch]$Force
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

foreach ($cmd in 'git', 'python') {
    $path = (Get-Command $cmd -ErrorAction SilentlyContinue).Path
    if (-not $path) {
        Write-Host "❌ ERROR: '$cmd' not found. Run 01-server-bootstrap.ps1 first." -ForegroundColor Red
        exit 1
    }
    Write-Host "[OK] $cmd found at $path"
}

$pyVer = python --version 2>&1
if ($pyVer -notmatch 'Python 3\.12\.') {
    Write-Host "⚠️  WARN: Python version is $pyVer (expected 3.12)" -ForegroundColor Yellow
    Write-Host "         Пакет install хийхэд нийцгүй байж магадгүй." -ForegroundColor Yellow
}
else {
    Write-Host "[OK] $pyVer"
}

# =============================================================================
# Stage 1: Prep install directory
# =============================================================================
Write-Stage "Stage 1: Install directory"

if (Test-Path $InstallDir) {
    if ($Force) {
        Write-Host "[FORCE] Removing existing $InstallDir..." -ForegroundColor Yellow
        Remove-Item -Recurse -Force $InstallDir
    }
    else {
        Write-Host "⚠️  Directory already exists: $InstallDir" -ForegroundColor Yellow
        $gitDir = Join-Path $InstallDir '.git'
        if (Test-Path $gitDir) {
            Write-Host "[INFO] Existing git repo detected — will pull instead of clone" -ForegroundColor Cyan
        }
        else {
            Write-Host "❌ ERROR: $InstallDir exists but is not a git repo." -ForegroundColor Red
            Write-Host "   Use -Force to wipe and re-clone." -ForegroundColor Yellow
            exit 1
        }
    }
}

$parent = Split-Path -Parent $InstallDir
if (-not (Test-Path $parent)) {
    New-Item -ItemType Directory -Path $parent -Force | Out-Null
}

# =============================================================================
# Stage 2: Clone or pull
# =============================================================================
Write-Stage "Stage 2: Clone / update repo"

$cloneUrl = $RepoUrl
if ($GitHubPAT -and $RepoUrl -match '^https://github\.com/') {
    $cloneUrl = $RepoUrl -replace '^https://github\.com/', "https://${GitHubPAT}@github.com/"
    Write-Host "[INFO] Using PAT auth for clone" -ForegroundColor Cyan
}
elseif (-not $GitHubPAT) {
    Write-Host "⚠️  No GITHUB_PAT provided — public repo эсвэл cached credentials хэрэгтэй" -ForegroundColor Yellow
}

if (Test-Path (Join-Path $InstallDir '.git')) {
    Write-Host "[PULL] $InstallDir..." -ForegroundColor Green
    Push-Location $InstallDir
    try {
        git fetch --all --prune
        git pull --ff-only
        Write-Host "[OK] Repo updated" -ForegroundColor Green
    }
    finally {
        Pop-Location
    }
}
else {
    Write-Host "[CLONE] $RepoUrl → $InstallDir" -ForegroundColor Green
    git clone $cloneUrl $InstallDir
    Write-Host "[OK] Repo cloned" -ForegroundColor Green
}

# Sanity check
if (-not (Test-Path (Join-Path $InstallDir 'requirements.txt'))) {
    Write-Host "❌ ERROR: requirements.txt not found in $InstallDir" -ForegroundColor Red
    exit 1
}

# =============================================================================
# Stage 3: Python venv
# =============================================================================
Write-Stage "Stage 3: Python virtual environment"

$venvDir = Join-Path $InstallDir 'venv'
$venvPy = Join-Path $venvDir 'Scripts\python.exe'

if (Test-Path $venvPy) {
    $vver = & $venvPy --version
    Write-Host "[SKIP] venv already exists: $vver" -ForegroundColor Yellow
}
else {
    Write-Host "[CREATE] venv at $venvDir..." -ForegroundColor Green
    Push-Location $InstallDir
    try {
        python -m venv venv
    }
    finally {
        Pop-Location
    }
    Write-Host "[OK] venv created" -ForegroundColor Green
}

# =============================================================================
# Stage 4: pip upgrade + install
# =============================================================================
Write-Stage "Stage 4: Install dependencies"

$venvPip = Join-Path $venvDir 'Scripts\pip.exe'

Write-Host "[UPGRADE] pip, setuptools, wheel..." -ForegroundColor Green
& $venvPy -m pip install --upgrade --quiet pip setuptools wheel

$reqFile = Join-Path $InstallDir 'requirements.txt'
Write-Host "[INSTALL] requirements.txt..." -ForegroundColor Green
& $venvPip install --quiet -r $reqFile

# Sanity check imports
Write-Host "[CHECK] Import sanity..." -ForegroundColor Green
$checkScript = @'
import sys
try:
    import pyodbc, patchright.sync_api, loguru, pydantic, tenacity, emails
    print(f"[OK] pyodbc {pyodbc.version}")
    print(f"[OK] patchright imported")
    print(f"[OK] loguru {loguru.__version__}")
    print(f"[OK] pydantic {pydantic.VERSION}")
    print(f"[OK] tenacity imported")
    print(f"[OK] emails {emails.__version__}")
except ImportError as e:
    print(f"[FAIL] {e}")
    sys.exit(1)
'@
$checkScript | & $venvPy -

if ($LASTEXITCODE -ne 0) {
    Write-Host "❌ Import sanity failed" -ForegroundColor Red
    exit 1
}

# =============================================================================
# Stage 5: Copy .env template (if .env not present)
# =============================================================================
Write-Stage "Stage 5: .env configuration"

$envFile = Join-Path $InstallDir '.env'
$envExample = Join-Path $InstallDir '.env.example'

if (-not (Test-Path $envFile)) {
    if (Test-Path $envExample) {
        Copy-Item $envExample $envFile
        Write-Host "[OK] Copied .env.example → .env (ШИНЭЧЛЭХ ХЭРЭГТЭЙ)" -ForegroundColor Yellow
        Write-Host "     Edit $envFile and fill in:" -ForegroundColor Yellow
        Write-Host "       - MSSQL_CONNECTION_STRING (vercom_app credentials)" -ForegroundColor Yellow
        Write-Host "       - BRAND_F_* / BRAND_M_* platform credentials (optional Phase 1)" -ForegroundColor Yellow
    }
    else {
        Write-Host "⚠️  .env.example not found. Create .env manually." -ForegroundColor Yellow
    }
}
else {
    Write-Host "[SKIP] .env already exists ($envFile)" -ForegroundColor Yellow
}

# =============================================================================
# Final summary
# =============================================================================
Write-Stage "Clone + venv complete"

Write-Host "Install location: $InstallDir" -ForegroundColor Green
Write-Host "Python venv:      $venvDir" -ForegroundColor Green

Write-Host ""
Write-Host "Next step:" -ForegroundColor Green
Write-Host "  1. Edit .env: $envFile" -ForegroundColor White
Write-Host "  2. Run: .\03-db-verify.ps1 (schema-г check/apply)" -ForegroundColor White
Write-Host "  3. Run: .\04-playwright-install.ps1 (chromium суулгах)" -ForegroundColor White
Write-Host ""

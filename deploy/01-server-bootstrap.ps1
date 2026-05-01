<#
.SYNOPSIS
    VerCom server PC-ийн ОДНОГОГИЙН one-time bootstrap script.
    Windows Server 2019/2022 дээр running хийнэ (хувилбар Windows 10/11 Pro-д ч ажиллана).

.DESCRIPTION
    Энэ script нь дараах зүйлсийг суулгана:
      1. Chocolatey (Windows-ийн package manager)
      2. Git for Windows
      3. Python 3.12 (latest patch)
      4. Visual C++ redistributable (pyodbc-д)
      5. Microsoft ODBC Driver 18 for SQL Server
      6. Microsoft SQL Server 2022 Express
      7. SQL Server Management Studio (optional, UI-аар шалгахад хэрэгтэй)
      8. PowerShell 7 (modern cmdlets)

.USAGE
    ⚠️  ADMIN эрхтэй PowerShell-д ажиллуулна (Start → cmd | powershell → "Run as Administrator")
    PS> cd C:\VerCom\deploy
    PS> Set-ExecutionPolicy -Scope Process Bypass -Force
    PS> .\01-server-bootstrap.ps1

.NOTES
    Re-run аюулгүй — idempotent. Суугаагүй бол суулгана, сууж байгаа бол skip.
    ~15-25 минутын дотор дуусна (Internet хурд + SQL Server installer 1GB+).
#>

[CmdletBinding()]
param(
    [switch]$SkipSqlServer,
    [switch]$SkipSsms,
    [switch]$Force
)

$ErrorActionPreference = 'Stop'

# =============================================================================
# Helper functions
# =============================================================================
function Write-Stage {
    param([string]$Msg)
    Write-Host ""
    Write-Host "============================================================" -ForegroundColor Cyan
    Write-Host "  $Msg" -ForegroundColor Cyan
    Write-Host "============================================================" -ForegroundColor Cyan
}

function Test-Admin {
    $currentUser = [Security.Principal.WindowsIdentity]::GetCurrent()
    $principal = New-Object Security.Principal.WindowsPrincipal($currentUser)
    return $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
}

function Test-CommandExists {
    param([string]$Name)
    $null -ne (Get-Command $Name -ErrorAction SilentlyContinue)
}

function Test-ChocoPackage {
    param([string]$Name)
    try {
        $list = & choco list --local-only --exact $Name 2>$null
        return $list -match "^$Name\s"
    }
    catch {
        return $false
    }
}

# =============================================================================
# Stage 0: Preflight
# =============================================================================
Write-Stage "Stage 0: Preflight check"

if (-not (Test-Admin)) {
    Write-Host "❌ ERROR: This script must run as Administrator." -ForegroundColor Red
    Write-Host "   Right-click PowerShell → 'Run as Administrator'" -ForegroundColor Yellow
    exit 1
}
Write-Host "[OK] Running as Administrator" -ForegroundColor Green

$winVersion = (Get-CimInstance Win32_OperatingSystem).Caption
Write-Host "[INFO] Windows version: $winVersion"

$psVersion = $PSVersionTable.PSVersion
Write-Host "[INFO] PowerShell version: $psVersion"

# =============================================================================
# Stage 1: Chocolatey
# =============================================================================
Write-Stage "Stage 1: Chocolatey package manager"

if (Test-CommandExists 'choco') {
    Write-Host "[SKIP] Chocolatey already installed: $(choco --version)" -ForegroundColor Yellow
}
else {
    Write-Host "[INSTALL] Chocolatey..." -ForegroundColor Green
    Set-ExecutionPolicy Bypass -Scope Process -Force
    [System.Net.ServicePointManager]::SecurityProtocol = 3072
    Invoke-Expression ((New-Object System.Net.WebClient).DownloadString('https://community.chocolatey.org/install.ps1'))
    
    # Refresh env so `choco` is available in this session
    $env:Path = [System.Environment]::GetEnvironmentVariable('Path', 'Machine') + ';' + [System.Environment]::GetEnvironmentVariable('Path', 'User')
    Write-Host "[OK] Chocolatey installed: $(choco --version)" -ForegroundColor Green
}

# =============================================================================
# Stage 2: Git
# =============================================================================
Write-Stage "Stage 2: Git for Windows"

if (Test-CommandExists 'git') {
    Write-Host "[SKIP] Git already installed: $(git --version)" -ForegroundColor Yellow
}
else {
    Write-Host "[INSTALL] Git..." -ForegroundColor Green
    choco install -y git --params "/GitOnlyOnPath /NoShellIntegration"
    $env:Path = [System.Environment]::GetEnvironmentVariable('Path', 'Machine') + ';' + [System.Environment]::GetEnvironmentVariable('Path', 'User')
    Write-Host "[OK] Git installed: $(git --version)" -ForegroundColor Green
}

# =============================================================================
# Stage 3: Python 3.12
# =============================================================================
Write-Stage "Stage 3: Python 3.12"

$pythonOk = $false
if (Test-CommandExists 'python') {
    $ver = python --version 2>&1
    if ($ver -match 'Python 3\.12\.') {
        Write-Host "[SKIP] Python 3.12 already present: $ver" -ForegroundColor Yellow
        $pythonOk = $true
    }
    else {
        Write-Host "[WARN] Found $ver, installing Python 3.12 alongside..." -ForegroundColor Yellow
    }
}

if (-not $pythonOk) {
    Write-Host "[INSTALL] Python 3.12..." -ForegroundColor Green
    choco install -y python312 --params "/InstallDir:C:\Python312"
    $env:Path = [System.Environment]::GetEnvironmentVariable('Path', 'Machine') + ';' + [System.Environment]::GetEnvironmentVariable('Path', 'User')
    
    if (Test-CommandExists 'python') {
        Write-Host "[OK] Python installed: $(python --version)" -ForegroundColor Green
    }
    else {
        Write-Host "[WARN] python.exe not in PATH yet — may require shell restart" -ForegroundColor Yellow
    }
}

# =============================================================================
# Stage 4: Visual C++ Redistributable
# =============================================================================
Write-Stage "Stage 4: Visual C++ Redistributable (for pyodbc)"

if (Test-ChocoPackage 'vcredist140') {
    Write-Host "[SKIP] vcredist140 already installed" -ForegroundColor Yellow
}
else {
    Write-Host "[INSTALL] Visual C++ Redistributable..." -ForegroundColor Green
    choco install -y vcredist140
}

# =============================================================================
# Stage 5: Microsoft ODBC Driver 18 for SQL Server
# =============================================================================
Write-Stage "Stage 5: Microsoft ODBC Driver 18 for SQL Server"

$odbcInstalled = $false
try {
    $drivers = [System.Data.Odbc.OdbcFactory]::Instance | Out-Null  # just to trigger
    # Manual check via registry
    $odbcRoot = "HKLM:\SOFTWARE\ODBC\ODBCINST.INI"
    if (Test-Path "$odbcRoot\ODBC Driver 18 for SQL Server") {
        Write-Host "[SKIP] ODBC Driver 18 already installed" -ForegroundColor Yellow
        $odbcInstalled = $true
    }
    elseif (Test-Path "$odbcRoot\ODBC Driver 17 for SQL Server") {
        Write-Host "[INFO] ODBC Driver 17 present; installing 18 as well (more secure)" -ForegroundColor Cyan
    }
}
catch {
    Write-Host "[INFO] ODBC check failed, will install anyway" -ForegroundColor Cyan
}

if (-not $odbcInstalled) {
    Write-Host "[INSTALL] ODBC Driver 18..." -ForegroundColor Green
    choco install -y sqlserver-odbcdriver
}

# =============================================================================
# Stage 6: SQL Server 2022 Express
# =============================================================================
if ($SkipSqlServer) {
    Write-Stage "Stage 6: SQL Server Express — SKIPPED (--SkipSqlServer)"
}
else {
    Write-Stage "Stage 6: SQL Server 2022 Express"
    
    $existingInstance = Get-Service -Name "MSSQL`$SQLEXPRESS" -ErrorAction SilentlyContinue
    if ($existingInstance) {
        Write-Host "[SKIP] SQL Server Express already installed: $($existingInstance.DisplayName)" -ForegroundColor Yellow
        Write-Host "       Status: $($existingInstance.Status)" -ForegroundColor Yellow
    }
    else {
        Write-Host "[INSTALL] SQL Server 2022 Express... (this takes 5-10 min)" -ForegroundColor Green
        choco install -y sql-server-express
        
        Start-Sleep -Seconds 3
        $svc = Get-Service -Name "MSSQL`$SQLEXPRESS" -ErrorAction SilentlyContinue
        if ($svc) {
            Write-Host "[OK] SQL Server Express installed: $($svc.DisplayName)" -ForegroundColor Green
        }
        else {
            Write-Host "[WARN] SQL Server service not detected. Installer may have renamed instance." -ForegroundColor Yellow
            Write-Host "       Run: Get-Service | Where-Object Name -like '*SQL*'" -ForegroundColor Yellow
        }
    }
}

# =============================================================================
# Stage 7: SQL Server Management Studio (optional GUI)
# =============================================================================
if ($SkipSsms) {
    Write-Stage "Stage 7: SSMS — SKIPPED (--SkipSsms)"
}
else {
    Write-Stage "Stage 7: SQL Server Management Studio (SSMS)"
    
    if (Test-ChocoPackage 'sql-server-management-studio') {
        Write-Host "[SKIP] SSMS already installed" -ForegroundColor Yellow
    }
    else {
        Write-Host "[INSTALL] SSMS... (may take 10+ min, downloads ~700MB)" -ForegroundColor Green
        choco install -y sql-server-management-studio
    }
}

# =============================================================================
# Stage 8: PowerShell 7 (optional, but useful)
# =============================================================================
Write-Stage "Stage 8: PowerShell 7"

if (Test-CommandExists 'pwsh') {
    Write-Host "[SKIP] PowerShell 7 already installed: $(pwsh --version)" -ForegroundColor Yellow
}
else {
    Write-Host "[INSTALL] PowerShell 7..." -ForegroundColor Green
    choco install -y powershell-core
}

# =============================================================================
# Final summary
# =============================================================================
Write-Stage "Bootstrap complete — summary"

$summary = [PSCustomObject]@{
    Chocolatey   = (Test-CommandExists 'choco')
    Git          = (Test-CommandExists 'git')
    Python       = (Test-CommandExists 'python')
    PowerShell7  = (Test-CommandExists 'pwsh')
    SqlServer    = $null -ne (Get-Service -Name "MSSQL`$SQLEXPRESS" -ErrorAction SilentlyContinue)
    OdbcDriver18 = (Test-Path "HKLM:\SOFTWARE\ODBC\ODBCINST.INI\ODBC Driver 18 for SQL Server")
}
$summary | Format-Table -AutoSize

Write-Host ""
Write-Host "Next step:" -ForegroundColor Green
Write-Host "  1. Restart PowerShell session (PATH changes пересканчилагдсан)" -ForegroundColor White
Write-Host "  2. Run: .\02-clone-and-venv.ps1" -ForegroundColor White
Write-Host ""

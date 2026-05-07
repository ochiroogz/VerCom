<#
.SYNOPSIS
    Windows Task Scheduler-д VerCom ажлуудыг бүртгэх.

.DESCRIPTION
    XML template-уудыг InstallDir + UserSID-аар орлуулж, schtasks-аар register хийнэ.

    Үүсгэх tasks:
      - VerCom\TrendHunter-Hourly   (цаг тутам, 30 мин timeout)
      - VerCom\DailySnapshot        (00:05 өдөр бүр)
      - VerCom\NaverKeywordScan     (2 долоо хоног тутам Даваа 02:30, 6h timeout)

    Admin эрхтэй run хэрэгтэй (schtasks /Create-д).

.PARAMETER InstallDir
    VerCom install хавтас (default: C:\VerCom).

.PARAMETER RunAsUser
    Ажлуудыг ямар user-ийн нэрэн дор ажиллуулах (default: current user).
    "SYSTEM" гэж заасан бол S4U logon type-тай LocalSystem-д ажилна.

.PARAMETER Remove
    Бүртгэсэн tasks-г устгах зориулалттай.

.EXAMPLE
    # Admin PowerShell-д run:
    .\05-wts-register.ps1 -InstallDir C:\VerCom

.EXAMPLE
    # Tasks устгах:
    .\05-wts-register.ps1 -Remove

.NOTES
    Re-run хийж болно — /Create /F force-аар replace хийнэ.
#>

[CmdletBinding()]
param(
    [string]$InstallDir = "C:\VerCom",
    [string]$RunAsUser = "",
    [switch]$Remove
)

$ErrorActionPreference = 'Stop'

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

# =============================================================================
# Preflight
# =============================================================================
Write-Stage "WTS task registration"

if (-not (Test-Admin)) {
    Write-Host "❌ ERROR: Must run as Administrator" -ForegroundColor Red
    exit 1
}

$tasks = @(
    @{ Name = "VerCom\TrendHunter-Hourly";        Template = "VerCom-TrendHunter-Hourly.xml.template" }
    @{ Name = "VerCom\DailySnapshot";             Template = "VerCom-DailySnapshot-Daily.xml.template" }
    @{ Name = "VerCom\MorningBrief";              Template = "VerCom-MorningBrief-Daily.xml.template" }
    @{ Name = "VerCom\NaverKeywordScan";          Template = "VerCom-NaverKeywordScan-Daily.xml.template" }
    # Phase 1 (active): keyword scout every 4h + price advisor daily 08:15
    @{ Name = "VerCom\AblyKeywordScout-Every4h";  Template = "VerCom-AblyKeywordScout-Hourly.xml.template" }
    @{ Name = "VerCom\PriceAdvisor-Daily";        Template = "VerCom-PriceAdvisor-Daily.xml.template" }
)

# =============================================================================
# Remove mode
# =============================================================================
if ($Remove) {
    foreach ($t in $tasks) {
        Write-Host "[REMOVE] $($t.Name)" -ForegroundColor Yellow
        schtasks /Delete /TN $t.Name /F 2>$null
    }
    Write-Host "[OK] Removed" -ForegroundColor Green
    exit 0
}

# =============================================================================
# Determine user SID
# =============================================================================
if ([string]::IsNullOrEmpty($RunAsUser)) {
    $currentUser = [Security.Principal.WindowsIdentity]::GetCurrent()
    $userSID = $currentUser.User.Value
    Write-Host "[INFO] Run as current user: $($currentUser.Name) (SID: $userSID)" -ForegroundColor Cyan
}
elseif ($RunAsUser -eq "SYSTEM") {
    $userSID = "S-1-5-18"
    Write-Host "[INFO] Run as SYSTEM (SID: $userSID)" -ForegroundColor Cyan
}
else {
    $userObj = New-Object System.Security.Principal.NTAccount($RunAsUser)
    $userSID = $userObj.Translate([System.Security.Principal.SecurityIdentifier]).Value
    Write-Host "[INFO] Run as: $RunAsUser (SID: $userSID)" -ForegroundColor Cyan
}

# =============================================================================
# Render and register each task
# =============================================================================
$tasksDir = Join-Path (Split-Path -Parent $MyInvocation.MyCommand.Path) 'tasks'

foreach ($t in $tasks) {
    Write-Stage "Register: $($t.Name)"

    $templatePath = Join-Path $tasksDir $t.Template
    if (-not (Test-Path $templatePath)) {
        Write-Host "[SKIP] Template not found: $templatePath" -ForegroundColor Yellow
        continue
    }

    $xml = Get-Content $templatePath -Raw
    $xml = $xml -replace '\{USER_SID\}', $userSID
    $xml = $xml -replace '\{INSTALL_DIR\}', ($InstallDir -replace '\\', '\\')

    $tmpXml = [IO.Path]::GetTempFileName() + '.xml'
    try {
        [IO.File]::WriteAllText($tmpXml, $xml, [Text.Encoding]::Unicode)

        $out = schtasks /Create /TN $t.Name /XML $tmpXml /F 2>&1
        if ($LASTEXITCODE -eq 0) {
            Write-Host "[OK] Registered $($t.Name)" -ForegroundColor Green
        }
        else {
            Write-Host "❌ schtasks failed:" -ForegroundColor Red
            $out | ForEach-Object { Write-Host "   $_" -ForegroundColor Red }
        }
    }
    finally {
        Remove-Item $tmpXml -ErrorAction SilentlyContinue
    }
}

# =============================================================================
# Verify
# =============================================================================
Write-Stage "Verification"

Write-Host "Registered VerCom tasks:" -ForegroundColor Cyan
foreach ($t in $tasks) {
    schtasks /Query /TN $t.Name /FO LIST 2>$null | Where-Object { $_ -match '(TaskName|Status|Next Run Time|Schedule):' } | ForEach-Object { Write-Host "  $_" }
    Write-Host ""
}

Write-Host ""
Write-Host "Next:" -ForegroundColor Green
Write-Host "  - Manually run once to verify (no Cloudflare block expected):" -ForegroundColor White
Write-Host "      schtasks /Run /TN 'VerCom\AblyKeywordScout-Every4h'" -ForegroundColor White
Write-Host "      schtasks /Run /TN 'VerCom\PriceAdvisor-Daily'" -ForegroundColor White
Write-Host "      schtasks /Run /TN 'VerCom\MorningBrief'" -ForegroundColor White
Write-Host "  - Check logs:  $InstallDir\logs\" -ForegroundColor White
Write-Host "  - Check DB:    SELECT COUNT(*) FROM KeywordSearchResults, ProductDecisions" -ForegroundColor White
Write-Host ""
Write-Host "If AblyKeywordScout fails with 'cloudflare_blocked':" -ForegroundColor Yellow
Write-Host "  1. RDP to the server and run interactive unlock:" -ForegroundColor White
Write-Host "       cd $InstallDir" -ForegroundColor White
Write-Host "       .\venv\Scripts\python.exe -m src.tasks.ably_unlock" -ForegroundColor White
Write-Host "  2. Solve the Turnstile, press Enter to save cookies" -ForegroundColor White
Write-Host "  3. Cooldown auto-expires after ABLY_BLOCK_COOLDOWN_HOURS (default 6h)" -ForegroundColor White
Write-Host ""

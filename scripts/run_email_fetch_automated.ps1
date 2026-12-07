# =============================================================================
# IPOS Daily Research Email Fetch — Automated Headless Execution Script
#
# Connects to WEB.DE IMAP over SSL, retrieves approved research emails (Chartzeit),
# converts them into clean Markdown (.md) in data\inbox\research\, and records receipts.
# =============================================================================

[CmdletBinding()]
param(
    [string]$RepoRoot = "",
    [string]$PythonExe = "",
    [int]$KeepLogs = 14,
    [int]$DaysLookback = 7
)

$ErrorActionPreference = "Stop"

if (-not $RepoRoot) {
    if ($PSScriptRoot) {
        $RepoRoot = Split-Path -Parent $PSScriptRoot
    } else {
        $RepoRoot = (Get-Location).Path
    }
}

function Log-Message([string]$Msg) {
    $timestamp = (Get-Date).ToString("yyyy-MM-dd HH:mm:ss")
    Write-Host "[$timestamp] [ipos-email-fetch] $Msg"
}

# --- 1. Path Resolution ---
if (-not (Test-Path $RepoRoot)) {
    Write-Error "RepoRoot does not exist: $RepoRoot"
    exit 2
}

$LogsDir = Join-Path $RepoRoot "logs\email_fetch"
if (-not (Test-Path $LogsDir)) {
    New-Item -ItemType Directory -Path $LogsDir -Force | Out-Null
}

$ExportsDir = Join-Path $RepoRoot "data\exports"
if (-not (Test-Path $ExportsDir)) {
    New-Item -ItemType Directory -Path $ExportsDir -Force | Out-Null
}

# Locate Python: prefer repo .venv, fallback to PATH or uv
if (-not $PythonExe) {
    $venvPy = Join-Path $RepoRoot ".venv\Scripts\python.exe"
    if (Test-Path $venvPy) {
        $PythonExe = $venvPy
    } else {
        $uvPy = (Get-Command "python.exe" -ErrorAction SilentlyContinue)
        if ($uvPy) {
            $PythonExe = $uvPy.Source
        } else {
            Write-Error "No python.exe found in .venv or PATH."
            exit 3
        }
    }
}

$ScriptPath = Join-Path $RepoRoot "scripts\fetch_research_emails.py"
if (-not (Test-Path $ScriptPath)) {
    Write-Error "Fetch script not found at: $ScriptPath"
    exit 4
}

# --- 2. Log File Setup & Rotation ---
$DateStamp = (Get-Date).ToString("yyyy-MM-dd")
$LogFile = Join-Path $LogsDir "email_fetch_$DateStamp.log"

# Keep newest N log files
$oldLogs = Get-ChildItem -Path $LogsDir -Filter "email_fetch_*.log" | Sort-Object LastWriteTime -Descending | Select-Object -Skip $KeepLogs
foreach ($f in $oldLogs) {
    Remove-Item $f.FullName -Force -ErrorAction SilentlyContinue
}

Log-Message "Starting daily research email fetch..."
Log-Message "Python : $PythonExe"
Log-Message "Script : $ScriptPath"
Log-Message "Log    : $LogFile"

# --- 3. Execute Headless Fetch ---
$StartTime = Get-Date

try {
    $prevEAP = $ErrorActionPreference
    $ErrorActionPreference = "Continue"
    & $PythonExe -X utf8 $ScriptPath --days $DaysLookback 2>&1 | Tee-Object -FilePath $LogFile
    $ExitCode = $LASTEXITCODE
    $ErrorActionPreference = $prevEAP
} catch {
    $ExitCode = 1
    $_ | Out-File -FilePath $LogFile -Append
}

$EndTime = Get-Date
$DurationSec = [math]::Round(($EndTime - $StartTime).TotalSeconds, 2)

# --- 4. Write Status JSON ---
$StatusRecord = [ordered]@{
    timestamp = $EndTime.ToString("o")
    success = ($ExitCode -eq 0)
    exit_code = $ExitCode
    duration_seconds = $DurationSec
    log_file = $LogFile
}

$StatusJsonPath = Join-Path $ExportsDir "email_fetch_status.json"
$StatusRecord | ConvertTo-Json -Depth 3 | Out-File -FilePath $StatusJsonPath -Encoding utf8

if ($ExitCode -eq 0) {
    Log-Message "Email fetch completed successfully in ${DurationSec}s."
    exit 0
} else {
    Log-Message "Email fetch failed with exit code $ExitCode. Inspect $LogFile."
    exit $ExitCode
}

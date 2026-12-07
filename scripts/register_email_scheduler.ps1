# =============================================================================
# IPOS Research Email Poller — Windows Task Scheduler Registration
#
# Registers a scheduled task that wakes up every 30 minutes (customizable),
# headless, checks WEB.DE IMAP for research/analyst emails, converts them
# into Markdown (.md) in data\inbox\research\, and records receipts.
#
# USAGE:
#   .\scripts\register_email_scheduler.ps1                      # register/update (every 30m)
#   .\scripts\register_email_scheduler.ps1 -IntervalMinutes 15  # every 15 minutes
#   .\scripts\register_email_scheduler.ps1 -Status              # check task status & last run
#   .\scripts\register_email_scheduler.ps1 -Unregister          # remove the task
#   .\scripts\register_email_scheduler.ps1 -RunNow              # trigger one run immediately
# =============================================================================

[CmdletBinding()]
param(
    [switch]$Unregister,
    [switch]$RunNow,
    [switch]$Status,
    [string]$TaskName = "IPOS Research Email Poller",
    [string]$RepoRoot = "",
    [int]$IntervalMinutes = 30
)

$ErrorActionPreference = "Stop"

if (-not $RepoRoot) {
    if ($PSScriptRoot) {
        $RepoRoot = Split-Path -Parent $PSScriptRoot
    } else {
        $RepoRoot = (Get-Location).Path
    }
}

function Info($msg) { Write-Host "[ipos-email-scheduler] $msg" }
function Fail($msg) { Write-Error "[ipos-email-scheduler] $msg"; exit 1 }

# --- 1. Query Status Mode ---
if ($Status) {
    $existing = Get-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue
    if (-not $existing) {
        Info "Task '$TaskName' is NOT registered."
        exit 0
    }
    $info = Get-ScheduledTaskInfo -TaskName $TaskName -ErrorAction SilentlyContinue
    Info "Task Name       : $TaskName"
    Info "State           : $($existing.State)"
    Info "Last Run Time   : $($info.LastRunTime)"
    Info "Last Task Result: $($info.LastTaskResult)"
    Info "Next Run Time   : $($info.NextRunTime)"
    
    $statusJson = Join-Path $RepoRoot "data\exports\email_fetch_status.json"
    if (Test-Path $statusJson) {
        Info "--- Latest Email Fetch Status Record ---"
        Get-Content $statusJson | Write-Host
    }
    exit 0
}

# --- 2. Unregister Mode ---
if ($Unregister) {
    if (Get-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue) {
        Unregister-ScheduledTask -TaskName $TaskName -Confirm:$false
        Info "Task '$TaskName' removed successfully."
    } else {
        Info "Task '$TaskName' not present; nothing to remove."
    }
    exit 0
}

# --- 3. Clean up legacy task name if present ---
$legacy = Get-ScheduledTask -TaskName "IPOS Daily Email Fetch" -ErrorAction SilentlyContinue
if ($legacy) {
    Unregister-ScheduledTask -TaskName "IPOS Daily Email Fetch" -Confirm:$false
    Info "Removed legacy task 'IPOS Daily Email Fetch'."
}

# --- 4. Resolve Headless Python Executable ---
$PythonwExe = Join-Path $RepoRoot ".venv\Scripts\pythonw.exe"
if (-not (Test-Path $PythonwExe)) {
    $foundPyw = Get-Command "pythonw.exe" -ErrorAction SilentlyContinue
    if ($foundPyw) {
        $PythonwExe = $foundPyw.Source
    } else {
        Fail "pythonw.exe (headless Python) not found in .venv or PATH."
    }
}

$FetchScript = Join-Path $RepoRoot "scripts\fetch_research_emails.py"
if (-not (Test-Path $FetchScript)) {
    Fail "Fetch script not found at: $FetchScript"
}

$ActionArgs = "`"$FetchScript`""

Info "Repo Root : $RepoRoot"
Info "Engine    : Headless Python ($PythonwExe)"
Info "Script    : $FetchScript"
Info "Schedule  : Every $IntervalMinutes minutes (24/7, zero console popup)"

# --- 5. Build Trigger / Settings / Action ---
$Trigger = New-ScheduledTaskTrigger -Daily -At "00:00"
$rep = (New-ScheduledTaskTrigger -Once -At "00:00" -RepetitionInterval (New-TimeSpan -Minutes $IntervalMinutes)).Repetition
$Trigger.Repetition = $rep

$Settings = New-ScheduledTaskSettingsSet `
    -StartWhenAvailable `
    -DontStopIfGoingOnBatteries `
    -AllowStartIfOnBatteries `
    -ExecutionTimeLimit (New-TimeSpan -Minutes 20) `
    -MultipleInstances IgnoreNew

# Using pythonw.exe guarantees Windows opens NO console window
$Action = New-ScheduledTaskAction `
    -Execute $PythonwExe `
    -Argument $ActionArgs `
    -WorkingDirectory $RepoRoot

$Principal = New-ScheduledTaskPrincipal -UserId $env:USERNAME -LogonType Interactive -RunLevel Limited

# --- 6. Register Task ---
$existing = Get-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue
if ($existing) {
    Set-ScheduledTask -TaskName $TaskName -Trigger $Trigger -Settings $Settings -Action $Action | Out-Null
    Info "Task '$TaskName' successfully UPDATED."
} else {
    Register-ScheduledTask -TaskName $TaskName `
        -Action $Action -Trigger $Trigger -Settings $Settings `
        -Principal $Principal -Description `
        "IPOS recurring research email poller: checks WEB.DE IMAP every $IntervalMinutes minutes for Chartzeit analyst ideas." | Out-Null
    Info "Task '$TaskName' successfully REGISTERED."
}

# --- 7. Immediate Run ---
if ($RunNow) {
    Info "Triggering task '$TaskName' now..."
    Start-ScheduledTask -TaskName $TaskName
    Start-Sleep -Seconds 3
    $state = (Get-ScheduledTask -TaskName $TaskName).State
    Info "Task current state: $state"
}

Info "Done."

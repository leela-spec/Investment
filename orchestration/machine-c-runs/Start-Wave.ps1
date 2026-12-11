<#
.SYNOPSIS
  Start one wave of Machine C Goose runs. Owner runs this in a normal PowerShell.
.EXAMPLE
  powershell -NoProfile -ExecutionPolicy Bypass -File C:\GitDev\Investment\orchestration\machine-c-runs\Start-Wave.ps1 -Wave 0
  powershell -NoProfile -ExecutionPolicy Bypass -File C:\GitDev\Investment\orchestration\machine-c-runs\Start-Wave.ps1 -Wave 1
.NOTES
  Wave 0 runs the smoke test in this window. Wave 1 opens one window per run so the three runs work in parallel.
  The API key is read only by the shared runner from the DPAPI file; this script never touches it.
#>
param(
    [ValidateSet('0', '1', '')][string]$Wave = '',
    [string]$Run = '',
    [int]$MaxTurns = 35,
    [string]$Builtins = 'developer'
)

# Several runs in parallel windows: -Run R2,R3 -MaxTurns 30
if ($Run -match ',') {
    foreach ($one in ($Run -split ',')) {
        $procArgs = @('-NoExit', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', "`"$PSCommandPath`"", '-Run', $one.Trim(), '-MaxTurns', "$MaxTurns", '-Builtins', $Builtins)
        Start-Process powershell.exe -ArgumentList $procArgs -WindowStyle Normal
        Write-Host "Started $($one.Trim()) in its own window."
    }
    return
}
# Single run (pilot style): -Run RUN-04 -MaxTurns 35
if ($Run) {
    & powershell.exe -NoProfile -ExecutionPolicy Bypass -File 'C:\GitDev\apexai-os-meta\ki-basis\Goose&API\Invoke-GooseRun.ps1' -RepoWin 'C:\GitDev\Investment' -RepoWsl '/mnt/c/GitDev/Investment' -RunDir 'C:\GitDev\Investment\orchestration\machine-c-runs' -Run $Run -MaxTurns $MaxTurns -Builtins $Builtins
    return
}
if (-not $Wave) { throw 'Give -Wave 0|1 or -Run RUN-xx.' }

$Runner = 'C:\GitDev\apexai-os-meta\ki-basis\Goose&API\Invoke-GooseRun.ps1'
$Common = @('-RepoWin', 'C:\GitDev\Investment', '-RepoWsl', '/mnt/c/GitDev/Investment', '-RunDir', 'C:\GitDev\Investment\orchestration\machine-c-runs')

$Runs = @{
    '0' = @(@{ Run = 'RUN-00'; Turns = 10; Builtins = 'developer' })
    '1' = @(
        @{ Run = 'RUN-01'; Turns = 60; Builtins = 'developer' },
        @{ Run = 'RUN-02'; Turns = 60; Builtins = 'developer' },
        @{ Run = 'RUN-03'; Turns = 60; Builtins = 'developer,computercontroller' }
    )
}

foreach ($r in $Runs[$Wave]) {
    $runArgs = @('-Run', $r.Run, '-MaxTurns', "$($r.Turns)", '-Builtins', $r.Builtins)
    if ($Wave -eq '0') {
        & powershell.exe -NoProfile -ExecutionPolicy Bypass -File $Runner @Common @runArgs
        Get-Content 'C:\GitDev\Investment\orchestration\machine-c-runs\runs-out\RUN-00.md' -ErrorAction SilentlyContinue
    }
    else {
        $procArgs = @('-NoExit', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', "`"$Runner`"") + $Common + $runArgs
        Start-Process powershell.exe -ArgumentList $procArgs -WindowStyle Normal
        Write-Host "Started $($r.Run) in its own window."
    }
}

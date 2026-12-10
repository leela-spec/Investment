<#
.SYNOPSIS
  Run one chart-alert work step as a standalone `claude -p` call billed to the Leela API organization.

.DESCRIPTION
  Reads <Run>.prompt.md and <Run>.tools.txt from this folder, loads the Leela API key from a
  DPAPI-encrypted file (created once by the owner, readable only by this Windows user),
  runs Claude Code headless in C:\GitDev\Investment with a hard dollar cap, saves the JSON
  result next to the prompt and appends one line to RUNLOG.md. The key lives only in this
  process and is removed at the end. The script never prints the key.

.EXAMPLE
  & C:\GitDev\Investment\orchestration\chart-alerts-runs\Invoke-IposRun.ps1 -Run RUN-00 -BudgetUsd 0.3
#>
param(
    [Parameter(Mandatory = $true)][string]$Run,
    [string]$Model = 'sonnet',
    [ValidateSet('low', 'medium', 'high', 'xhigh', 'max')][string]$Effort = 'medium',
    [double]$BudgetUsd = 1.0,
    [string]$ResumeSession = ''
)

$ErrorActionPreference = 'Stop'
$utf8 = New-Object System.Text.UTF8Encoding($false)
$OutputEncoding = $utf8
[Console]::OutputEncoding = $utf8

$Repo = 'C:\GitDev\Investment'
$RunDir = Join-Path $Repo 'orchestration\chart-alerts-runs'
$PromptFile = Join-Path $RunDir "$Run.prompt.md"
$ToolsFile = Join-Path $RunDir "$Run.tools.txt"
$ApiConfig = Join-Path $env:USERPROFILE '.claude-api'
$KeyFile = Join-Path $ApiConfig 'leela-key.dpapi'

foreach ($f in @($PromptFile, $ToolsFile)) {
    if (-not (Test-Path $f)) { throw "Missing file: $f" }
}
if (-not (Test-Path $KeyFile)) {
    throw "Key file missing: $KeyFile. Create it once with the command in README.md (section 'One-time key setup')."
}

# System-prompt append: global operator rules + project rules (the .claude-api profile loads neither).
$Append = Join-Path $RunDir '_system_append.generated.md'
$parts = @(
    '# Global operator rules (copy of C:\Users\gehma\.claude\CLAUDE.md)',
    (Get-Content -Raw -Encoding UTF8 (Join-Path $env:USERPROFILE '.claude\CLAUDE.md')),
    '# Project rules (copy of C:\GitDev\Investment\AGENTS.md)',
    (Get-Content -Raw -Encoding UTF8 (Join-Path $Repo 'AGENTS.md')),
    '# Run rules',
    'You run headless with a dollar cap. Do only what the prompt names. Write your report to the file the prompt names. Never print, log or commit secret values.'
)
[IO.File]::WriteAllText($Append, ($parts -join "`n`n"), $utf8)

$tools = @(Get-Content -Encoding UTF8 $ToolsFile | Where-Object { $_.Trim() -ne '' -and -not $_.TrimStart().StartsWith('#') } | ForEach-Object { $_.Trim() })
$stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$Out = Join-Path $RunDir "$Run.$stamp.result.json"

$claudeArgs = @(
    '-p',
    '--model', $Model,
    '--effort', $Effort,
    '--output-format', 'json',
    '--max-budget-usd', ([string]::Format([Globalization.CultureInfo]::InvariantCulture, '{0:0.00}', $BudgetUsd)),
    '--permission-mode', 'acceptEdits',
    '--append-system-prompt-file', $Append
)
if ($ResumeSession) { $claudeArgs += @('--resume', $ResumeSession) }
$claudeArgs += '--allowedTools'
$claudeArgs += $tools

# Load the key into this process only.
$secure = Get-Content $KeyFile | ConvertTo-SecureString
$bstr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secure)
try {
    $env:ANTHROPIC_API_KEY = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($bstr)
}
finally {
    [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($bstr)
}
$env:CLAUDE_CONFIG_DIR = $ApiConfig

Write-Host "[$Run] model=$Model effort=$Effort cap=`$$BudgetUsd tools=$($tools.Count) start=$stamp"
Push-Location $Repo
try {
    $prompt = [IO.File]::ReadAllText($PromptFile, $utf8)
    $raw = $prompt | & claude @claudeArgs
    [IO.File]::WriteAllText($Out, ($raw -join "`n"), $utf8)
}
finally {
    Pop-Location
    Remove-Item Env:\ANTHROPIC_API_KEY -ErrorAction SilentlyContinue
}

$summary = "parse-failed"
try {
    $r = Get-Content -Raw -Encoding UTF8 $Out | ConvertFrom-Json
    $cost = '{0:0.0000}' -f [double]$r.total_cost_usd
    $summary = "is_error=$($r.is_error) subtype=$($r.subtype) turns=$($r.num_turns) cost_usd=$cost session=$($r.session_id)"
}
catch { }
Write-Host "[$Run] $summary"
Write-Host "[$Run] result: $Out"
Add-Content -Encoding UTF8 -Path (Join-Path $RunDir 'RUNLOG.md') -Value "| $stamp | $Run | $Model/$Effort | $BudgetUsd | $summary |"

<#
.SYNOPSIS
  Run one chart-alert work step with Goose (WSL Ubuntu) on the Leela API key (direct Messages API, Team credits).

.DESCRIPTION
  Builds one instruction file from the global operator rules (~/.claude/CLAUDE.md), the run rules and
  <Run>.prompt.md. Goose loads the repo's AGENTS.md itself (default CONTEXT_FILE_NAMES). The key comes
  from the owner's DPAPI file, lives only in this process and the WSL child, and is never printed.
  Output: <Run>.<timestamp>.goose.json plus one line in RUNLOG.md.

.EXAMPLE
  powershell -NoProfile -ExecutionPolicy Bypass -File Invoke-GooseRun.ps1 -Run RUN-00 -MaxTurns 10
#>
param(
    [Parameter(Mandatory = $true)][string]$Run,
    [string]$Model = 'claude-sonnet-5-5',
    [int]$MaxTurns = 40,
    [string]$Builtins = 'developer'
)

$ErrorActionPreference = 'Stop'
$utf8 = New-Object System.Text.UTF8Encoding($false)
$OutputEncoding = $utf8
[Console]::OutputEncoding = $utf8

$Repo = 'C:\GitDev\Investment'
$RunDir = Join-Path $Repo 'orchestration\chart-alerts-runs'
$PromptFile = Join-Path $RunDir "$Run.prompt.md"
$KeyFile = Join-Path $env:USERPROFILE '.claude-api\leela-key.dpapi'
if (-not (Test-Path $PromptFile)) { throw "Missing file: $PromptFile" }
if (-not (Test-Path $KeyFile)) { throw "Key file missing: $KeyFile" }

$Instr = Join-Path $RunDir "_$Run.instructions.generated.md"
$parts = @(
    '# Global operator rules (copy of C:\Users\gehma\.claude\CLAUDE.md; Claude-Code-specific tool names do not apply to you)',
    (Get-Content -Raw -Encoding UTF8 (Join-Path $env:USERPROFILE '.claude\CLAUDE.md')),
    '# Run rules',
    '- You run unattended in WSL Ubuntu, working directory /mnt/c/GitDev/Investment (Windows path C:\GitDev\Investment). AGENTS.md of this repo is binding.',
    '- Retrieval: the qmd index lives on Windows. Call it from WSL as: cmd.exe /c "qmd search <term> -c ipos-former-blueprints -n 5" and cmd.exe /c "qmd get #<docid>:<line>:<count>". Never use --daemon or --full; never run qmd update or embed. Windows paths C:\X map to /mnt/c/X.',
    '- Do only what the task below names. Write only the files it names. Run no command that changes Docker, databases, Git history or system settings unless the task names that exact command.',
    '- Never print, log or commit secret values. Never read .env files.',
    '- Never create, change or delete /mnt/c/GitDev/Investment/.venv: it is the Windows environment of the scheduled IPOS jobs. Run uv only with --no-project (or in /tmp), never plain `uv run`/`uv sync` inside the repo.',
    '- IPOS never places orders. No order, position-size or cash fields anywhere.',
    '- End with the one-line reply the task asks for.',
    '# Task',
    [IO.File]::ReadAllText($PromptFile, $utf8)
)
[IO.File]::WriteAllText($Instr, ($parts -join "`n`n"), $utf8)
$InstrWsl = '/mnt/c/GitDev/Investment/orchestration/chart-alerts-runs/' + (Split-Path $Instr -Leaf)

$stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$Out = Join-Path $RunDir "$Run.$stamp.goose.json"

$secure = Get-Content $KeyFile | ConvertTo-SecureString
$bstr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secure)
try { $env:ANTHROPIC_API_KEY = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($bstr) }
finally { [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($bstr) }

$env:GOOSE_PROVIDER = 'anthropic'
$env:GOOSE_MODEL = $Model
$env:GOOSE_MODE = 'auto'
$env:GOOSE_MAX_TURNS = "$MaxTurns"
$env:GOOSE_DISABLE_KEYRING = '1'
$env:GOOSE_DISABLE_SESSION_NAMING = '1'
$env:WSLENV = 'ANTHROPIC_API_KEY/u:GOOSE_PROVIDER/u:GOOSE_MODEL/u:GOOSE_MODE/u:GOOSE_MAX_TURNS/u:GOOSE_DISABLE_KEYRING/u:GOOSE_DISABLE_SESSION_NAMING/u'

Write-Host "[$Run] goose model=$Model max_turns=$MaxTurns start=$stamp"
$exit = -1
try {
    $cmd = "cd /mnt/c/GitDev/Investment && ~/.local/bin/goose run --no-session --with-builtin $Builtins --output-format json --max-turns $MaxTurns -i '$InstrWsl'"
    $raw = & wsl.exe -d Ubuntu -- bash -lc $cmd 2>&1
    $exit = $LASTEXITCODE
    [IO.File]::WriteAllText($Out, (($raw | ForEach-Object { "$_" }) -join "`n"), $utf8)
}
finally {
    foreach ($n in @('ANTHROPIC_API_KEY', 'GOOSE_PROVIDER', 'GOOSE_MODEL', 'GOOSE_MODE', 'GOOSE_MAX_TURNS', 'GOOSE_DISABLE_KEYRING', 'GOOSE_DISABLE_SESSION_NAMING', 'WSLENV')) {
        Remove-Item "Env:\$n" -ErrorAction SilentlyContinue
    }
}
$size = (Get-Item $Out).Length
Write-Host "[$Run] exit=$exit output_bytes=$size result: $Out"
Add-Content -Encoding UTF8 -Path (Join-Path $RunDir 'RUNLOG.md') -Value "| $stamp | $Run | goose $Model | turns<=$MaxTurns | exit=$exit bytes=$size |"

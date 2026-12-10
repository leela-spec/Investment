<#
.SYNOPSIS
  Diagnose which claude -p variant the Leela Team credits accept. Prints only the reply text, never the key.
#>
param([Parameter(Mandatory = $true)][ValidateSet('plain', 'sonnet', 'sonnet-json', 'stdin', 'haiku', 'opus', 'rawapi')][string]$Variant)
$ErrorActionPreference = 'Stop'
$KeyFile = Join-Path $env:USERPROFILE '.claude-api\leela-key.dpapi'
$secure = Get-Content $KeyFile | ConvertTo-SecureString
$bstr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secure)
try { $env:ANTHROPIC_API_KEY = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($bstr) }
finally { [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($bstr) }
$env:CLAUDE_CONFIG_DIR = Join-Path $env:USERPROFILE '.claude-api'
Write-Host "key_prefix_ok=$($env:ANTHROPIC_API_KEY.StartsWith('sk-ant-')) key_length=$($env:ANTHROPIC_API_KEY.Length)"
Push-Location 'C:\GitDev\Investment'
try {
    switch ($Variant) {
        'plain'       { & claude -p "Reply with OK." }
        'sonnet'      { & claude -p --model sonnet "Reply with OK." }
        'sonnet-json' { & claude -p --model sonnet --output-format json "Reply with OK." }
        'stdin'       { "Reply with OK." | & claude -p }
        'haiku'       { & claude -p --model haiku "Reply with OK." }
        'opus'        { & claude -p --model opus "Reply with OK." }
        'rawapi'      {
            $headers = @{ 'x-api-key' = $env:ANTHROPIC_API_KEY; 'anthropic-version' = '2023-06-01'; 'content-type' = 'application/json' }
            $body = '{"model":"claude-haiku-5-5","max_tokens":5,"messages":[{"role":"user","content":"Reply with OK."}]}'
            try {
                $r = Invoke-RestMethod -Method Post -Uri 'https://api.anthropic.com/v1/messages' -Headers $headers -Body $body
                Write-Host "raw_api_ok text=$($r.content[0].text) model=$($r.model)"
            }
            catch {
                $msg = $_.ErrorDetails.Message
                if (-not $msg) { $msg = $_.Exception.Message }
                Write-Host "raw_api_error $msg"
            }
        }
    }
}
finally {
    Pop-Location
    Remove-Item Env:\ANTHROPIC_API_KEY -ErrorAction SilentlyContinue
}

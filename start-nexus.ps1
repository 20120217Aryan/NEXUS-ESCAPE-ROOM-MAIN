$ErrorActionPreference = 'Stop'
$nexusPython = Join-Path $PSScriptRoot '.venv/Scripts/python.exe'
$nexusAddress = 'http://127.0.0.1:4180/'
try {
    $nexusHealth = Invoke-RestMethod ($nexusAddress + 'api/health') -TimeoutSec 2
    if ($nexusHealth.model) {
        Start-Process $nexusAddress
        Write-Host 'NEXUS is already running. Opened the local app.'
        exit 0
    }
} catch {}
if (-not (Test-Path -LiteralPath $nexusPython)) {
    throw 'The local Python environment is missing. Run setup.ps1 first.'
}
$env:HF_HUB_OFFLINE = '1'
$env:TRANSFORMERS_OFFLINE = '1'
if (-not $env:NEXUS_MODEL) { $env:NEXUS_MODEL = 'qwen2.5-coder:7b' }
try { Invoke-RestMethod 'http://127.0.0.1:11434/api/tags' -TimeoutSec 2 | Out-Null }
catch {
    $nexusOllama = Get-Command ollama -ErrorAction SilentlyContinue
    if ($nexusOllama) { Start-Process -FilePath $nexusOllama.Source -ArgumentList 'serve' -WindowStyle Hidden }
    else { Write-Host 'Start Ollama before asking NEXUS a question.' }
}
# Ollama may be launching at the same time. Wait briefly for its local service;
# model and voice initialization then continue in the server background.
for ($nexusAttempt = 0; $nexusAttempt -lt 12; $nexusAttempt++) {
    try {
        Invoke-RestMethod 'http://127.0.0.1:11434/api/tags' -TimeoutSec 1 | Out-Null
        break
    } catch {
        if ($nexusAttempt -eq 0) { Write-Host 'Waiting for the local AI service to start...' }
        Start-Sleep -Milliseconds 500
    }
}
Write-Host 'NEXUS will be available at http://127.0.0.1:4180/'
Write-Host 'Keep this window open while playing. Press Ctrl+C to stop the local app.'
& $nexusPython -m uvicorn backend.app:app --host 127.0.0.1 --port 4180 --no-access-log --app-dir $PSScriptRoot

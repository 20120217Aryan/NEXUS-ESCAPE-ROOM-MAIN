param([string]$Python = '')
$ErrorActionPreference = 'Stop'
$nexusEnvironment = Join-Path $PSScriptRoot '.venv'
if (-not $Python) {
    $Python = (Get-Command python -ErrorAction Stop).Source
}
if (-not (Test-Path -LiteralPath (Join-Path $nexusEnvironment 'Scripts/python.exe'))) {
    & $Python -m venv $nexusEnvironment
    if ($LASTEXITCODE) { throw 'Could not create the Python environment. Use Python 3.12.' }
}
$nexusEnvironmentPython = Join-Path $nexusEnvironment 'Scripts/python.exe'
& $nexusEnvironmentPython -m pip install -r (Join-Path $PSScriptRoot 'requirements.txt')
if ($LASTEXITCODE) { throw 'Package installation failed.' }
& $nexusEnvironmentPython (Join-Path $PSScriptRoot 'backend/download_models.py')
if ($LASTEXITCODE) { throw 'Model download failed.' }
Write-Host 'Setup complete. Start Ollama with qwen2.5-coder:7b available, then run start-nexus.cmd.'

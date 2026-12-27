# Same as: python tools/strategy_profitability.py --update-canvas
$ErrorActionPreference = "Stop"
Set-Location (Split-Path $PSScriptRoot -Parent)
if (Test-Path .venv\Scripts\Activate.ps1) {
    . .venv\Scripts\Activate.ps1
}
python tools/strategy_profitability.py --update-canvas --verbose
Write-Host "Click Reload on the profitability canvas (or wait if the bot is running)."
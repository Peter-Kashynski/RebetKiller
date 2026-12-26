# Refresh P&L dashboard JSON (+ optional canvas embed). Does not run on every hand.
$ErrorActionPreference = "Stop"
Set-Location (Split-Path $PSScriptRoot -Parent)
python -c "from src.stats.profit_canvas import refresh_profit_dashboard_from_runs as r; r(quiet=False, write_sidecar=True)"
Write-Host "Click Reload on the profitability canvas."
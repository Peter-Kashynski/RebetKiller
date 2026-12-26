# One-shot: next showdown hand (win or loss) → CDP screenshot on profitability canvas.
$ErrorActionPreference = "Stop"
Set-Location (Split-Path $PSScriptRoot -Parent)
python -c @"
from src.config import ROOT
from src.stats.capture_next_showdown import arm_capture_next_showdown, clear_prior_dashboard_test_captures
from src.stats.profit_canvas import write_dashboard_json
from src.stats.strategy_pnl import aggregate_strategy_pnl_paths, discover_watch_logs
n = clear_prior_dashboard_test_captures()
if n:
    paths = discover_watch_logs(ROOT / 'runs')
    write_dashboard_json(aggregate_strategy_pnl_paths(paths), write_sidecar=True)
    print(f'Cleared {n} prior dashboard test capture(s); dashboard JSON updated.')
p = arm_capture_next_showdown()
print('Armed:', p)
"@
Write-Host "Note: armed showdown test no longer adds dashboard tiles — gallery is won pots over 20bb only."
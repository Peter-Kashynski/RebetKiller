# One-shot: next winning hand (any size) → CDP screenshot on profitability canvas.
$ErrorActionPreference = "Stop"
Set-Location (Split-Path $PSScriptRoot -Parent)
python -c "from src.stats.capture_next_win import arm_capture_next_win; p=arm_capture_next_win(); print('Armed:', p)"
Write-Host "Win any pot (DOM-first bot running) — canvas refreshes after hand_end."
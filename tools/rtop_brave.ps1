# Top-up harness — Brave CDP :9223
$ErrorActionPreference = "Stop"
Set-Location (Join-Path $PSScriptRoot "..")
. (Join-Path $PSScriptRoot "Set-TerminalLabel.ps1") -Label "RebetKiller · top-up test Brave :9223"
$venv = Join-Path $PWD ".venv\Scripts\Activate.ps1"
if (Test-Path $venv) { . $venv }
& python (Join-Path $PSScriptRoot "test_top_up.py") --dom-config "config\dom\rebet_brave.json" @args
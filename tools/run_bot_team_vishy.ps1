# TEAM - Vishy on Vivaldi :9225.
$ErrorActionPreference = "Stop"
. "$PSScriptRoot\BotLaunch.ps1"
Start-RebetKillerBot `
    -Label "RebetKiller - TEAM Vishy :9225" `
    -LogPath "runs\team_vishy.jsonl" `
    -PythonArgs @(
    "-m", "src.main",
    "--dom-first", "--fps", "2", "--execute",
    "--strategy", "team_vishy",
    "--dom-config", "config\dom\rebet_vivaldi.json",
    "--cdp-url", "http://127.0.0.1:9225",
    "--log", "runs\team_vishy.jsonl"
)

# TEAM - Robjungle on Edge :9226.
$ErrorActionPreference = "Stop"
. "$PSScriptRoot\BotLaunch.ps1"
Start-RebetKillerBot `
    -Label "RebetKiller - TEAM Robjungle :9226" `
    -LogPath "runs\team_robjungle.jsonl" `
    -PythonArgs @(
    "-m", "src.main",
    "--dom-first", "--fps", "2", "--execute",
    "--strategy", "team_robjungle",
    "--dom-config", "config\dom\rebet_edge.json",
    "--cdp-url", "http://127.0.0.1:9226",
    "--log", "runs\team_robjungle.jsonl"
)

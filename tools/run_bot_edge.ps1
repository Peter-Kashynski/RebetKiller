# Restart Edge bot — stop, clear, run (CDP :9226).
$ErrorActionPreference = "Stop"
. "$PSScriptRoot\BotLaunch.ps1"
Start-RebetKillerBot `
    -Label "RebetKiller · Edge bot :9226" `
    -LogPath "runs\dom_watch_edge.jsonl" `
    -PythonArgs @(
    "-m", "src.main",
    "--dom-first", "--fps", "2", "--execute",
    "--strategy", "pairs_ak",
    "--dom-config", "config\dom\rebet_edge.json",
    "--cdp-url", "http://127.0.0.1:9226",
    "--log", "runs\dom_watch_edge.jsonl"
)

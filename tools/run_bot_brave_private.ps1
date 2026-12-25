# Restart Brave Private bot — stop, clear, run (CDP :9224).
$ErrorActionPreference = "Stop"
. "$PSScriptRoot\BotLaunch.ps1"
Start-RebetKillerBot `
    -Label "RebetKiller · Brave Private bot :9224" `
    -LogPath "runs\dom_watch_brave_private.jsonl" `
    -PythonArgs @(
    "-m", "src.main",
    "--dom-first", "--fps", "2", "--execute",
    "--strategy", "pairs_ak",
    "--dom-config", "config\dom\rebet_brave_private.json",
    "--cdp-url", "http://127.0.0.1:9224",
    "--log", "runs\dom_watch_brave_private.jsonl"
)
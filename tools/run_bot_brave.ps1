# Restart Brave bot — stop, clear, run (CDP :9223).
$ErrorActionPreference = "Stop"
. "$PSScriptRoot\BotLaunch.ps1"
Start-RebetKillerBot `
    -Label "RebetKiller · Brave bot :9223" `
    -LogPath "runs\dom_watch_brave.jsonl" `
    -PythonArgs @(
    "-m", "src.main",
    "--dom-first", "--fps", "2", "--execute",
    "--strategy", "pairs_ak",
    "--dom-config", "config\dom\rebet_brave.json",
    "--cdp-url", "http://127.0.0.1:9223",
    "--log", "runs\dom_watch_brave.jsonl"
)
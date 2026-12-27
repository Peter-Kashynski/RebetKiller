# Restart Vivaldi bot — stop, clear, run (CDP :9225).
$ErrorActionPreference = "Stop"
. "$PSScriptRoot\BotLaunch.ps1"
Start-RebetKillerBot `
    -Label "RebetKiller · Vivaldi bot :9225" `
    -LogPath "runs\dom_watch_vivaldi.jsonl" `
    -PythonArgs @(
    "-m", "src.main",
    "--dom-first", "--fps", "2", "--execute",
    "--strategy", "pairs_ak",
    "--dom-config", "config\dom\rebet_vivaldi.json",
    "--cdp-url", "http://127.0.0.1:9225",
    "--log", "runs\dom_watch_vivaldi.jsonl"
)

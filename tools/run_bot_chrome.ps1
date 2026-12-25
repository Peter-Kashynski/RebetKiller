# Restart Chrome bot — stop old process, clear terminal, run (CDP :9222 from dom config).
$ErrorActionPreference = "Stop"
. "$PSScriptRoot\BotLaunch.ps1"
Start-RebetKillerBot `
    -Label "RebetKiller · Chrome bot :9222" `
    -LogPath "runs\dom_watch.jsonl" `
    -PythonArgs @(
    "-m", "src.main",
    "--dom-first", "--fps", "2", "--execute",
    "--strategy", "pairs_ak",
    "--dom-config", "config\dom\rebet.json",
    "--log", "runs\dom_watch.jsonl"
)
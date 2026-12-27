


# TEAM — bobbymack on Brave :9223.
$ErrorActionPreference = "Stop"
. "$PSScriptRoot\BotLaunch.ps1"
Start-RebetKillerBot `
    -Label "RebetKiller · TEAM bobbymack :9223" `
    -LogPath "runs\team_bobbymack.jsonl" `
    -PythonArgs @(
    "-m", "src.main",
    "--dom-first", "--fps", "2", "--execute",
    "--strategy", "team_bobbymack",
    "--dom-config", "config\dom\rebet_brave.json",
    "--cdp-url", "http://127.0.0.1:9223",
    "--log", "runs\team_bobbymack.jsonl"
)
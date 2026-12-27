# TEAM — johnbowerisanit on Brave Private :9224.
$ErrorActionPreference = "Stop"
. "$PSScriptRoot\BotLaunch.ps1"
Start-RebetKillerBot `
    -Label "RebetKiller · TEAM johnbowerisanit :9224" `
    -LogPath "runs\team_johnbowerisanit.jsonl" `
    -PythonArgs @(
    "-m", "src.main",
    "--dom-first", "--fps", "2", "--execute",
    "--strategy", "team_johnbowerisanit",
    "--dom-config", "config\dom\rebet_brave_private.json",
    "--cdp-url", "http://127.0.0.1:9224",
    "--log", "runs\team_johnbowerisanit.jsonl"
)
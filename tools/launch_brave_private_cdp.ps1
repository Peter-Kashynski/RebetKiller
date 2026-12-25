# Poker bot — Brave Private window for play.rebet.app (CDP port 9224).
# Use a separate profile/port from launch_brave_cdp.ps1 (9223) so both can run.
$paths = @(
    "C:\Program Files\BraveSoftware\Brave-Browser\Application\brave.exe",
    "C:\Program Files (x86)\BraveSoftware\Brave-Browser\Application\brave.exe",
    "$env:LOCALAPPDATA\BraveSoftware\Brave-Browser\Application\brave.exe"
)
$brave = $paths | Where-Object { Test-Path $_ } | Select-Object -First 1
if (-not $brave) {
    Write-Error "Brave not found. Install Brave or set path in this script."
    exit 1
}
$userData = Join-Path $env:LOCALAPPDATA "RebetKillerBravePrivateCDP"
New-Item -ItemType Directory -Force -Path $userData | Out-Null
$args = @(
    "--remote-debugging-port=9224",
    "--user-data-dir=$userData",
    "--incognito",
    "https://play.rebet.app/"
)
Write-Host "Starting Brave (Private window) with CDP on port 9224"
Write-Host "Profile: $userData"
Write-Host ""
Write-Host "Run bot:"
Write-Host "  python -m src.main --dom-first --fps 2 --execute --strategy pairs_ak ``"
Write-Host "    --dom-config config\dom\rebet_brave_private.json ``"
Write-Host "    --cdp-url http://127.0.0.1:9224 ``"
Write-Host "    --log runs\dom_watch_brave_private.jsonl"
Write-Host ""
Write-Host "Log in and open a table in THIS Brave private window only."
Write-Host "Close any older Brave-on-9224 instance before starting again."
Start-Process -FilePath $brave -ArgumentList $args
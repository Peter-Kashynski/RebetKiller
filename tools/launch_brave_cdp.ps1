# Poker bot DOM probe — Brave window for play.rebet.app (parallel with Chrome on 9222).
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
$userData = Join-Path $env:LOCALAPPDATA "RebetKillerBraveCDP"
New-Item -ItemType Directory -Force -Path $userData | Out-Null
$args = @(
    "--remote-debugging-port=9223",
    "--user-data-dir=$userData",
    "https://play.rebet.app/"
)
Write-Host "Starting Brave with CDP on port 9223"
Write-Host "Profile: $userData"
Write-Host "Run bot: --dom-first --execute --cdp-url http://127.0.0.1:9223 --dom-config config\dom\rebet_brave.json ..."
Write-Host "Log in and open a table in THIS Brave window only."
Start-Process -FilePath $brave -ArgumentList $args
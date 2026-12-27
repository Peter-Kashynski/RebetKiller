# Poker bot — Vivaldi window for play.rebet.app (CDP port 9225).
$paths = @(
    "$env:LOCALAPPDATA\Vivaldi\Application\vivaldi.exe",
    "C:\Program Files\Vivaldi\Application\vivaldi.exe",
    "C:\Program Files (x86)\Vivaldi\Application\vivaldi.exe"
)
$vivaldi = $paths | Where-Object { Test-Path $_ } | Select-Object -First 1
if (-not $vivaldi) {
    Write-Error "Vivaldi not found. Install Vivaldi or set path in this script."
    exit 1
}
$userData = Join-Path $env:LOCALAPPDATA "RebetKillerVivaldiCDP"
New-Item -ItemType Directory -Force -Path $userData | Out-Null
$args = @(
    "--remote-debugging-port=9225",
    "--user-data-dir=$userData",
    "--no-first-run",
    "https://play.rebet.app/"
)
Write-Host "Starting Vivaldi with CDP on port 9225"
Write-Host "Profile: $userData"
Write-Host "Log in and open a table in THIS Vivaldi window only."
Start-Process -FilePath $vivaldi -ArgumentList $args

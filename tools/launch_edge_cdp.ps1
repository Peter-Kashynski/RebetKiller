# Poker bot — Edge window for play.rebet.app (CDP port 9226).
$paths = @(
    "C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    "C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    "$env:LOCALAPPDATA\Microsoft\Edge\Application\msedge.exe"
)
$edge = $paths | Where-Object { Test-Path $_ } | Select-Object -First 1
if (-not $edge) {
    Write-Error "Edge not found. Install Edge or set path in this script."
    exit 1
}
$userData = Join-Path $env:LOCALAPPDATA "RebetKillerEdgeCDP"
New-Item -ItemType Directory -Force -Path $userData | Out-Null
$args = @(
    "--remote-debugging-port=9226",
    "--user-data-dir=$userData",
    "--no-first-run",
    "https://play.rebet.app/"
)
Write-Host "Starting Edge with CDP on port 9226"
Write-Host "Profile: $userData"
Write-Host "Log in and open a table in THIS Edge window only."
Start-Process -FilePath $edge -ArgumentList $args

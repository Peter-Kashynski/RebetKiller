# Poker bot DOM probe — use THIS Chrome window for play.rebet.app (not your everyday Chrome).
$chrome = "C:\Program Files\Google\Chrome\Application\chrome.exe"
if (-not (Test-Path $chrome)) {
    Write-Error "Chrome not found at $chrome"
    exit 1
}
$userData = Join-Path $env:LOCALAPPDATA "RebetKillerChromeCDP"
New-Item -ItemType Directory -Force -Path $userData | Out-Null
$args = @(
    "--remote-debugging-port=9222",
    "--user-data-dir=$userData",
    "https://play.rebet.app/"
)
Write-Host "Starting Chrome with CDP on port 9222"
Write-Host "Profile: $userData"
Write-Host "Log in and open a table in THIS window only."
Start-Process -FilePath $chrome -ArgumentList $args
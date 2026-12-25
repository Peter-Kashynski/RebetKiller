# Restart all 3 bots by running rc.ps1 / rb.ps1 / rp.ps1 in the Chrome, Brave, and BravePrivate tabs.
$ErrorActionPreference = "Stop"
. "$PSScriptRoot\BotLaunch.ps1"
Set-Location (Join-Path $PSScriptRoot "..")

$extId = "rebetkiller.rebetkiller-restart-terminals"
$vsix = Join-Path $PSScriptRoot "cursor-restart-terminals\rebetkiller-restart-terminals.vsix"
$installed = @(cursor --list-extensions 2>$null)
if ($installed -notcontains $extId) {
    if (-not (Test-Path $vsix)) {
        throw "Restart helper is missing: $vsix"
    }
    cursor --install-extension $vsix | Out-Host
    Write-Host "Installed the restart helper. Reload Cursor once (Ctrl+Shift+P -> Developer: Reload Window), then run .\tools\ra.ps1 again."
    exit 1
}

$runs = Join-Path $PWD "runs"
if (-not (Test-Path $runs)) {
    New-Item -ItemType Directory -Path $runs | Out-Null
}

$request = Join-Path $runs "restart_terminals.request"
$ack = Join-Path $runs "restart_terminals.ack.json"
if (Test-Path $ack) { Remove-Item $ack -Force }
if (Test-Path $request) { Remove-Item $request -Force }

$logs = @(
    "runs\dom_watch.jsonl",
    "runs\dom_watch_brave.jsonl",
    "runs\dom_watch_brave_private.jsonl"
)
foreach ($log in $logs) {
    Stop-RebetBotLog -LogPath $log
}

$stopDeadline = (Get-Date).AddSeconds(8)
do {
    $stillRunning = @($logs | Where-Object { Test-RebetBotLog -LogPath $_ })
    if ($stillRunning.Count -eq 0) { break }
    Start-Sleep -Milliseconds 200
} while ((Get-Date) -lt $stopDeadline)

Start-Sleep -Milliseconds 500
Set-Content -Path $request -Value (Get-Date).ToString("o") -Encoding ascii

$ackDeadline = (Get-Date).AddSeconds(8)
while (-not (Test-Path $ack) -and (Get-Date) -lt $ackDeadline) {
    Start-Sleep -Milliseconds 200
}

if (-not (Test-Path $ack)) {
    Write-Host "The restart helper did not respond. Reload Cursor once (Ctrl+Shift+P -> Developer: Reload Window), then run .\tools\ra.ps1 again."
    exit 1
}

$result = Get-Content $ack -Raw | ConvertFrom-Json
if ($result.ok) {
    Write-Host "Ran .\tools\rc.ps1 in Chrome, .\tools\rb.ps1 in Brave, and .\tools\rp.ps1 in BravePrivate."
    exit 0
}

Write-Host "Could not find these terminal tabs: $($result.missing -join ', ')"
Write-Host "Open tabs: $($result.terminals -join ', ')"
exit 1

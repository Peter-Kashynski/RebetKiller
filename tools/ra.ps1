# Restart team bots by running rb/rp/rv/re in the named browser terminals.
# Chrome is skipped for now so that table can be played by hand.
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
    "runs\dom_watch_brave.jsonl",
    "runs\dom_watch_brave_private.jsonl",
    "runs\dom_watch_vivaldi.jsonl",
    "runs\dom_watch_edge.jsonl",
    "runs\team_bobbymack.jsonl",
    "runs\team_johnbowerisanit.jsonl",
    "runs\team_vishy.jsonl",
    "runs\team_robjungle.jsonl"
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

$ackDeadline = (Get-Date).AddSeconds(10)
while (-not (Test-Path $ack) -and (Get-Date) -lt $ackDeadline) {
    Start-Sleep -Milliseconds 200
}

if (-not (Test-Path $ack)) {
    Write-Host "The restart helper did not respond. Reload Cursor once (Ctrl+Shift+P -> Developer: Reload Window), then run .\tools\ra.ps1 again."
    exit 1
}

$result = Get-Content $ack -Raw | ConvertFrom-Json
$expected = @(
    @{ label = "Brave"; cmd = ".\tools\rb.ps1" },
    @{ label = "BravePrivate"; cmd = ".\tools\rp.ps1" },
    @{ label = "Vivaldi"; cmd = ".\tools\rv.ps1" },
    @{ label = "Edge"; cmd = ".\tools\re.ps1" }
)
$sentCmds = @($result.sent | ForEach-Object { [string]$_.cmd })
$chromeStarted = $sentCmds -contains ".\tools\rc.ps1"
if ($chromeStarted) {
    Stop-RebetBotLog -LogPath "runs\dom_watch.jsonl"
    Write-Host "Stopped the Chrome bot. Reload Cursor once (Ctrl+Shift+P -> Developer: Reload Window) so .\tools\ra.ps1 leaves Chrome alone."
}
$notSent = @($expected | Where-Object { $sentCmds -notcontains $_.cmd })
if ($notSent.Count -eq 0) {
    Write-Host "Ran .\tools\rb.ps1 in Brave, .\tools\rp.ps1 in BravePrivate, .\tools\rv.ps1 in Vivaldi, and .\tools\re.ps1 in Edge. Chrome was left alone."
    exit 0
}

$missingLabels = @($result.missing)
if ($notSent.Count -gt 0) {
    $missingLabels += @($notSent | ForEach-Object { $_.label })
}
$missingLabels = @($missingLabels | Select-Object -Unique)
Write-Host "Could not restart these bots: $($missingLabels -join ', ')"
Write-Host "Open tabs: $($result.terminals -join ', ')"
Write-Host "If Vivaldi or Edge is listed above, reload Cursor once (Ctrl+Shift+P -> Developer: Reload Window), then run .\tools\ra.ps1 again."
exit 1

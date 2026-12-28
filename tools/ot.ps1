# Open the six named Cursor terminals: Command, Chrome, Brave, BravePrivate, Vivaldi, Edge.
$ErrorActionPreference = "Stop"
Set-Location (Join-Path $PSScriptRoot "..")

$extId = "rebetkiller.rebetkiller-restart-terminals"
$wantVersion = "0.0.3"
$vsix = Join-Path $PSScriptRoot "cursor-restart-terminals\rebetkiller-restart-terminals.vsix"
$installed = @(cursor --list-extensions --show-versions 2>$null)
$have = $installed | Where-Object { $_ -like "$extId@*" } | Select-Object -First 1
if (-not $have -or $have -notlike "*@$wantVersion") {
    if (-not (Test-Path $vsix)) {
        throw "Terminal helper is missing: $vsix"
    }
    cursor --install-extension $vsix --force | Out-Host
    Write-Host "Installed the terminal helper $wantVersion. Reload Cursor once (Ctrl+Shift+P -> Developer: Reload Window), then run .\tools\ot.ps1 again."
    exit 1
}

$runs = Join-Path $PWD "runs"
if (-not (Test-Path $runs)) {
    New-Item -ItemType Directory -Path $runs | Out-Null
}

$request = Join-Path $runs "open_terminals.request"
$ack = Join-Path $runs "open_terminals.ack.json"
if (Test-Path $ack) { Remove-Item $ack -Force }
if (Test-Path $request) { Remove-Item $request -Force }

Set-Content -Path $request -Value (Get-Date).ToString("o") -Encoding ascii

$ackDeadline = (Get-Date).AddSeconds(10)
while (-not (Test-Path $ack) -and (Get-Date) -lt $ackDeadline) {
    Start-Sleep -Milliseconds 200
}

if (-not (Test-Path $ack)) {
    Write-Host "The terminal helper did not respond. Reload Cursor once (Ctrl+Shift+P -> Developer: Reload Window), then run .\tools\ot.ps1 again."
    exit 1
}

$result = Get-Content $ack -Raw | ConvertFrom-Json
$wanted = @("Command", "Chrome", "Brave", "BravePrivate", "Vivaldi", "Edge")
$haveTabs = @($result.terminals)
$missing = @($wanted | Where-Object { $haveTabs -notcontains $_ })
if ($missing.Count -eq 0) {
    Write-Host "Named terminals ready: Command, Chrome, Brave, BravePrivate, Vivaldi, Edge."
    exit 0
}

Write-Host "Could not open these terminals: $($missing -join ', ')"
Write-Host "Open tabs: $($haveTabs -join ', ')"
exit 1

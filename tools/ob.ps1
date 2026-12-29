# Start the five ReBet CDP browsers: Chrome, Brave, BravePrivate, Vivaldi, Edge.
$ErrorActionPreference = "Stop"
Set-Location (Join-Path $PSScriptRoot "..")

function Test-CdpPort {
    param([Parameter(Mandatory)][int]$Port)
    try {
        if (Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue) {
            return $true
        }
    } catch {
    }
    try {
        $resp = Invoke-WebRequest -Uri "http://127.0.0.1:$Port/json/version" -UseBasicParsing -TimeoutSec 1
        return $resp.StatusCode -eq 200
    } catch {
        return $false
    }
}

$browsers = @(
    @{ Name = "Chrome"; Port = 9222; Script = "launch_chrome_cdp.ps1" },
    @{ Name = "Brave"; Port = 9223; Script = "launch_brave_cdp.ps1" },
    @{ Name = "BravePrivate"; Port = 9224; Script = "launch_brave_private_cdp.ps1" },
    @{ Name = "Vivaldi"; Port = 9225; Script = "launch_vivaldi_cdp.ps1" },
    @{ Name = "Edge"; Port = 9226; Script = "launch_edge_cdp.ps1" }
)

$already = @()
$started = @()
$failed = @()

foreach ($browser in $browsers) {
    $label = "$($browser.Name) :$($browser.Port)"
    if (Test-CdpPort -Port $browser.Port) {
        $already += $label
        continue
    }
    $script = Join-Path $PSScriptRoot $browser.Script
    try {
        & $script
        $started += $browser
    } catch {
        Write-Host "Could not start $($browser.Name): $($_.Exception.Message)"
        $failed += $label
    }
}

foreach ($browser in $started) {
    $label = "$($browser.Name) :$($browser.Port)"
    $deadline = (Get-Date).AddSeconds(15)
    while (-not (Test-CdpPort -Port $browser.Port) -and (Get-Date) -lt $deadline) {
        Start-Sleep -Milliseconds 300
    }
    if (-not (Test-CdpPort -Port $browser.Port)) {
        $failed += $label
    }
}

if ($already.Count -gt 0) {
    Write-Host "Already running: $($already -join ', ')"
}

$ready = @($browsers | Where-Object { Test-CdpPort -Port $_.Port } | ForEach-Object { "$($_.Name) :$($_.Port)" })
if ($failed.Count -eq 0 -and $ready.Count -eq $browsers.Count) {
    Write-Host "Browsers ready: Chrome :9222, Brave :9223, BravePrivate :9224, Vivaldi :9225, Edge :9226."
    Write-Host "Log in and open a table in each window."
    exit 0
}

if ($failed.Count -gt 0) {
    Write-Host "Could not start: $($failed -join ', ')"
}
if ($ready.Count -gt 0) {
    Write-Host "Ready: $($ready -join ', ')"
}
exit 1

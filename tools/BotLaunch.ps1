# Shared stop + clear + start for RebetKiller DOM bots (run from tools/).

function Stop-RebetBotLog {
    param([Parameter(Mandatory)][string]$LogPath)
    $logPattern = [regex]::Escape($LogPath)
    Get-CimInstance Win32_Process -Filter "Name='python.exe'" -ErrorAction SilentlyContinue |
        Where-Object { $_.CommandLine -match 'src\.main' -and $_.CommandLine -match $logPattern } |
        ForEach-Object {
            Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue
        }
}

function Test-RebetBotLog {
    param([Parameter(Mandatory)][string]$LogPath)
    $logPattern = [regex]::Escape($LogPath)
    $running = Get-CimInstance Win32_Process -Filter "Name='python.exe'" -ErrorAction SilentlyContinue |
        Where-Object { $_.CommandLine -match 'src\.main' -and $_.CommandLine -match $logPattern }
    return [bool]$running
}

function Start-PnlReloadWatchIfNeeded {
    $root = Join-Path $PSScriptRoot ".."
    $listening = $false
    try {
        $listening = [bool](Get-NetTCPConnection -LocalPort 18765 -State Listen -ErrorAction SilentlyContinue)
    } catch {
        $listening = $false
    }
    if ($listening) { return }
    $py = Join-Path $root ".venv\Scripts\python.exe"
    if (-not (Test-Path $py)) { $py = "python" }
    Start-Process -FilePath $py -ArgumentList "tools\pnl_canvas_reload_watch.py" -WorkingDirectory $root -WindowStyle Hidden | Out-Null
}

function Start-RebetKillerBot {
    param(
        [Parameter(Mandatory)][string]$Label,
        [Parameter(Mandatory)][string]$LogPath,
        [Parameter(Mandatory)][string[]]$PythonArgs
    )
    Set-Location (Join-Path $PSScriptRoot "..")
    . (Join-Path $PSScriptRoot "Set-TerminalLabel.ps1") -Label $Label
    Stop-RebetBotLog -LogPath $LogPath
    Start-PnlReloadWatchIfNeeded
    Clear-Host
    $venv = Join-Path $PWD ".venv\Scripts\Activate.ps1"
    if (Test-Path $venv) { . $venv }
    & python @PythonArgs
}

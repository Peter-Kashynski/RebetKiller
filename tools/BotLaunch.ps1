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

function Start-RebetKillerBot {
    param(
        [Parameter(Mandatory)][string]$Label,
        [Parameter(Mandatory)][string]$LogPath,
        [Parameter(Mandatory)][string[]]$PythonArgs
    )
    Set-Location (Join-Path $PSScriptRoot "..")
    . (Join-Path $PSScriptRoot "Set-TerminalLabel.ps1") -Label $Label
    Stop-RebetBotLog -LogPath $LogPath
    Clear-Host
    $venv = Join-Path $PWD ".venv\Scripts\Activate.ps1"
    if (Test-Path $venv) { . $venv }
    & python @PythonArgs
}

# Sets the integrated terminal tab name in Cursor / VS Code (OSC 0 + Windows title).
param(
    [Parameter(Mandatory = $true)]
    [string]$Label
)
$esc = [char]27
Write-Host -NoNewline "${esc}]0;$Label${esc}\"
try {
    $Host.UI.RawUI.WindowTitle = $Label
} catch {
    # Non-console hosts
}
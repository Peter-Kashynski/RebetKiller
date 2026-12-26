$flag = Join-Path $PSScriptRoot "..\runs\pause_auto_reseat.flag"
if (Test-Path $flag) { Remove-Item $flag }
Write-Host "Auto-reseat enabled again (top-up leave → max buy-in still works)."
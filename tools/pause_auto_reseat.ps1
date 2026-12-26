$flag = Join-Path $PSScriptRoot "..\runs\pause_auto_reseat.flag"
New-Item -ItemType File -Force -Path $flag | Out-Null
Write-Host "Auto-reseat paused — bot will not click SIT / TAKE THE SEAT."
Write-Host "Resume top-up reseat: .\tools\resume_auto_reseat.ps1"
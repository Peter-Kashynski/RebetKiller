$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$cf = "C:\Program Files (x86)\cloudflared\cloudflared.exe"
if (-not (Test-Path $cf)) {
  $found = Get-ChildItem "$env:ProgramFiles", "${env:ProgramFiles(x86)}" -Filter cloudflared.exe -Recurse -ErrorAction SilentlyContinue | Select-Object -First 1
  if (-not $found) { Write-Host "cloudflared not found"; exit 1 }
  $cf = $found.FullName
}

$log = Join-Path $env:TEMP "phone_dashboard_cf.log"
Remove-Item $log, "$log.err" -ErrorAction SilentlyContinue

Write-Host "starting dashboard server ..."
$server = Start-Process python -ArgumentList "tools\serve_dashboard.py" -WorkingDirectory $root -PassThru -WindowStyle Hidden
Start-Sleep -Seconds 3
if ($server.HasExited) { Write-Host "server failed to start"; exit 1 }

Write-Host "opening tunnel ..."
$tunnel = Start-Process $cf -ArgumentList "tunnel", "--url", "http://localhost:8765" -RedirectStandardOutput $log -RedirectStandardError "$log.err" -PassThru -WindowStyle Hidden

$url = $null
for ($i = 0; $i -lt 80; $i++) {
  Start-Sleep -Milliseconds 500
  $text = @()
  foreach ($f in @($log, "$log.err")) { if (Test-Path $f) { $text += Get-Content $f -ErrorAction SilentlyContinue } }
  $m = [regex]::Match(($text -join "`n"), "https://[a-z0-9-]+\.trycloudflare\.com")
  if ($m.Success) { $url = $m.Value; break }
  if ($tunnel.HasExited) { break }
}

if (-not $url) {
  Write-Host "no tunnel URL - see $log.err"
} else {
  Write-Host ""
  Write-Host "  SCAN THIS OR TYPE IT: $url" -ForegroundColor Cyan
  Write-Host ""
  try { python tools\qr.py $url } catch {}
  Set-Clipboard -Value $url
  Write-Host "  (also copied to clipboard)"
}

Write-Host "  local: http://localhost:8765/    Ctrl+C stops everything"
try { while ($true) { Start-Sleep -Seconds 5 } }
finally {
  foreach ($p in @($tunnel, $server)) { if ($p -and -not $p.HasExited) { Stop-Process -Id $p.Id -Force -ErrorAction SilentlyContinue } }
  Write-Host "stopped"
}


@echo off
setlocal EnableExtensions
chcp 65001 >nul
echo [WAIT] Waiting for StockMonitor backend on http://127.0.0.1:8186/api/health ...
powershell -NoProfile -ExecutionPolicy Bypass -Command "$ok=$false; for($i=0; $i -lt 60; $i++){ try { $r=Invoke-WebRequest -Uri 'http://127.0.0.1:8186/api/health' -UseBasicParsing -TimeoutSec 2; if($r.StatusCode -ge 200){ $ok=$true; break } } catch { }; Start-Sleep -Seconds 1 }; if($ok){ exit 0 } else { exit 1 }"
if errorlevel 1 (
  echo [WARN] StockMonitor backend did not respond yet. You can still use Wiki; StockMonitor pages need 8186.
  exit /b 0
)
echo [OK] StockMonitor backend is ready.
exit /b 0

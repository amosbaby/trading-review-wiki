@echo off
setlocal EnableExtensions
chcp 65001 >nul
echo [WAIT] Waiting for Trading Review Wiki static preview on http://127.0.0.1:1420 ...
powershell -NoProfile -ExecutionPolicy Bypass -Command "$ok=$false; for($i=0; $i -lt 90; $i++){ try { $r=Invoke-WebRequest -Uri 'http://127.0.0.1:1420/' -UseBasicParsing -TimeoutSec 2; if($r.StatusCode -ge 200){ $ok=$true; break } } catch { }; Start-Sleep -Seconds 1 }; if($ok){ exit 0 } else { exit 1 }"
if errorlevel 1 (
  echo [ERROR] Static preview did not respond on 127.0.0.1:1420.
  echo [HINT] Check the window titled "TRW Static Preview 1420".
  exit /b 1
)
echo [OK] Static preview is ready.
exit /b 0

@echo off
setlocal EnableExtensions
chcp 65001 >nul
cd /d "%~dp0"
set PATH=%~dp0.protoc\bin;%PATH%
set PROTOC=%~dp0.protoc\bin\protoc.exe
echo ========================================================
echo Tauri desktop dev mode - fixed resource config
echo The failing stockmonitor_embedded bundle glob was removed.
echo StockMonitor browser auto-open is disabled in this desktop mode.
echo StockMonitor is discovered from .\stockmonitor_embedded in dev mode.
echo ========================================================
echo.
if not exist node_modules (
  echo [INFO] node_modules not found. Running npm install first...
  call npm install
  if errorlevel 1 (
    echo [ERROR] npm install failed.
    pause
    exit /b 1
  )
)
if exist "%PROTOC%" (
  echo [OK] protoc found: %PROTOC%
) else (
  echo [WARN] protoc not found at %PROTOC%
)
set SM_NO_BROWSER=1
start "StockMonitor V20.2.18" "%~dp0START_STOCKMONITOR_ONLY_ASCII.bat"
call npm run tauri dev
pause

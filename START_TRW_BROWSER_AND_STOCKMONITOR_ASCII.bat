@echo off
setlocal EnableExtensions
chcp 65001 >nul
cd /d "%~dp0"
set ROOT=%~dp0
set PATH=%ROOT%.protoc\bin;%PATH%
set PROTOC=%ROOT%.protoc\bin\protoc.exe
set SM_NO_BROWSER=1
set BROWSER=none

echo ========================================================
echo Browser mode: Wiki dev server + StockMonitor backend
echo Wiki URL: http://127.0.0.1:1420/
echo StockMonitor URL: http://127.0.0.1:8186/?v=202180
echo ========================================================
if not exist node_modules\vite (
  echo [INFO] node_modules not found or incomplete. Running npm install...
  call npm install
  if errorlevel 1 pause & exit /b 1
)
start "StockMonitor Backend 8186" /D "%ROOT%" cmd /k "set SM_NO_BROWSER=1&&call START_STOCKMONITOR_ONLY_ASCII.bat"
echo [INFO] Starting Wiki dev server. If browser does not open, visit http://127.0.0.1:1420/
call npm run dev
pause

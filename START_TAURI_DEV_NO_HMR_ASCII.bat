@echo off
setlocal EnableExtensions
chcp 65001 >nul
cd /d "%~dp0"
set PATH=%~dp0.protoc\bin;%PATH%
set PROTOC=%~dp0.protoc\bin\protoc.exe
set SM_NO_BROWSER=1
set TRW_STABLE_DESKTOP=1
set TRW_DISABLE_HMR=1
set BROWSER=none
echo ========================================================
echo Tauri dev no-HMR fallback mode R3
echo Use only if stable desktop mode fails.
echo ========================================================
if not exist node_modules call npm install
start "StockMonitor V20.2.18 Backend" "%~dp0START_STOCKMONITOR_ONLY_ASCII.bat"
call npm run tauri dev
pause

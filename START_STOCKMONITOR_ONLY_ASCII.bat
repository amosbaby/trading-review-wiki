@echo off
setlocal EnableExtensions
chcp 65001 >nul
cd /d "%~dp0stockmonitor_embedded"
set SM_HOST=127.0.0.1
set SM_PORT=8186
if not defined SM_NO_BROWSER set SM_NO_BROWSER=0
set SM_ROOT=%cd%
echo ========================================================
echo StockMonitor V20.2.18 standalone
echo URL: http://127.0.0.1:8186/?v=202180
echo ========================================================
echo.
python -B -u -m stockmonitor.v20.app_server
if errorlevel 1 (
  echo.
  echo [WARN] python command failed. Trying py -3 ...
  py -3 -B -u -m stockmonitor.v20.app_server
)
pause

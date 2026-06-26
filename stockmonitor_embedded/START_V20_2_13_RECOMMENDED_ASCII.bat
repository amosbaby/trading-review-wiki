@echo off
setlocal EnableExtensions
cd /d "%~dp0"
set SM_HOST=127.0.0.1
set SM_PORT=8186
set SM_NO_BROWSER=0
set SM_ROOT=%cd%
echo ========================================================
echo StockMonitor V20.2.13 Quick Record Text Search Smart Refresh
echo URL     : http://127.0.0.1:8186/?v=202130
echo Health  : http://127.0.0.1:8186/api/health
echo Snapshot: RUN_V20_2_13_SNAPSHOT_STATUS_ASCII.bat
echo Install : INSTALL_V20_2_13_WINDOWS_AUTO_SNAPSHOT_TASKS_ASCII.bat
echo No Level-2. No broker. No auto order.
echo Keep this window open. Closing it stops the server.
echo ========================================================
python -B -u -m stockmonitor.v20.app_server
pause

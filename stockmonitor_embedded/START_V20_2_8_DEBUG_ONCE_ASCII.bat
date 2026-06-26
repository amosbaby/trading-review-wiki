@echo off
setlocal EnableExtensions
cd /d "%~dp0"
set SM_HOST=127.0.0.1
set SM_PORT=8186
set SM_NO_BROWSER=1
set SM_ROOT=%cd%
python -B -u -m stockmonitor.v20.app_server
pause

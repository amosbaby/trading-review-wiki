@echo off
setlocal EnableExtensions
cd /d "%~dp0"
set SM_ROOT=%cd%
python -B -m stockmonitor.v20.report_cli --kind morning --root "%cd%"
pause

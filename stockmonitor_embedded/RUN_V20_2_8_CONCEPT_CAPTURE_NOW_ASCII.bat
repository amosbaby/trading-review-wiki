@echo off
setlocal EnableExtensions
cd /d "%~dp0"
set SM_ROOT=%cd%
python -B -m stockmonitor.v20.ai_review_cli --root "%cd%" --kind intraday --capture-slice
pause

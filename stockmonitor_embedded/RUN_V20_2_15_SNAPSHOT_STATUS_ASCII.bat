@echo off
setlocal EnableExtensions
cd /d "%~dp0"
set SM_ROOT=%cd%
python -B -u -m stockmonitor.v20.snapshot_archive_cli --root "%cd%" --status
pause

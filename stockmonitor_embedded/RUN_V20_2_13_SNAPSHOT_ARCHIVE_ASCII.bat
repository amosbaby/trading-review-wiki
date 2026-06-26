@echo off
setlocal EnableExtensions
cd /d "%~dp0"
set SM_ROOT=%cd%
set LABEL=%~1
if "%LABEL%"=="" set LABEL=manual
python -B -u -m stockmonitor.v20.snapshot_archive_cli --root "%cd%" --label "%LABEL%" %2 %3 %4 %5

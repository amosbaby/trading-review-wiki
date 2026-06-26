@echo off
setlocal EnableExtensions
cd /d "%~dp0"
set SM_ROOT=%cd%
echo Running final snapshot archive plus event backtest...
python -B -u -m stockmonitor.v20.snapshot_archive_cli --root "%cd%" --label "manual_auto_replay" --refresh --crawl --event-backtest
pause

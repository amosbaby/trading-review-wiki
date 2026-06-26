@echo off
setlocal EnableExtensions
cd /d "%~dp0"
set SM_ROOT=%cd%
echo Running StockMonitor V20.2.11 event backtest replay with market refresh first...
python -B -u -m stockmonitor.v20.event_backtest_cli --refresh --crawl --archive --root "%cd%"
pause

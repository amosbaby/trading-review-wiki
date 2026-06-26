@echo off
setlocal EnableExtensions
cd /d "%~dp0"
set SM_ROOT=%cd%
echo Running StockMonitor V20.2.11 event backtest replay...
echo Flow: crawl public sources - archive current snapshot - event replay - T+1/T+3/T+5 labels.
python -B -u -m stockmonitor.v20.event_backtest_cli --crawl --archive --root "%cd%"
pause

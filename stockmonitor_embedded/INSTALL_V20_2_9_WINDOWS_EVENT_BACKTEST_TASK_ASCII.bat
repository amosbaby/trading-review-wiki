@echo off
setlocal EnableExtensions
cd /d "%~dp0"
echo Installing local Windows Scheduled Task for event backtest replay.
echo This generates a local research report only. It does not trade or connect to broker.
schtasks /Create /F /TN "StockMonitor_V20_2_11_Event_Backtest_1525" /SC DAILY /ST 15:25 /TR "cmd /c cd /d %cd% && set SM_ROOT=%cd% && python -B -m stockmonitor.v20.event_backtest_cli --crawl --archive --root %cd%" >nul
echo Done. Reports will be written to reports\event_backtest when the task runs.
echo To remove it, run UNINSTALL_V20_2_11_WINDOWS_EVENT_BACKTEST_TASK_ASCII.bat
pause

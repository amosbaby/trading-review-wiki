@echo off
setlocal EnableExtensions
cd /d "%~dp0"
echo Installing local Windows Scheduled Tasks for report generation.
echo The tasks generate markdown reports locally. They do not trade or connect to broker.
schtasks /Create /F /TN "StockMonitor_V20_2_11_Morning_0910" /SC DAILY /ST 09:10 /TR "cmd /c cd /d %cd% && python -B -m stockmonitor.v20.report_cli --kind morning --root %cd%" >nul
schtasks /Create /F /TN "StockMonitor_V20_2_11_Close_1510" /SC DAILY /ST 15:10 /TR "cmd /c cd /d %cd% && python -B -m stockmonitor.v20.report_cli --kind close --root %cd%" >nul
echo Done. Reports will be written to reports\daily when tasks run.
echo To remove them, run UNINSTALL_V20_2_11_WINDOWS_REPORT_TASKS_ASCII.bat
pause

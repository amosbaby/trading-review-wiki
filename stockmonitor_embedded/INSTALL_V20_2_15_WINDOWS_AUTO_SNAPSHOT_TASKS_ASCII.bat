@echo off
setlocal EnableExtensions
cd /d "%~dp0"
set ROOT=%cd%
echo Installing StockMonitor V20.2.13 automatic snapshot tasks.
echo These tasks only save public market snapshots and local research reports.
echo They do not connect to broker and do not place orders.
schtasks /Create /F /TN "StockMonitor_V20_2_15_Snapshot_0925" /SC DAILY /ST 09:25 /TR "\"%ROOT%\RUN_V20_2_15_SNAPSHOT_ARCHIVE_ASCII.bat\" 0925_auction --refresh" >nul
schtasks /Create /F /TN "StockMonitor_V20_2_15_Snapshot_0935" /SC DAILY /ST 09:35 /TR "\"%ROOT%\RUN_V20_2_15_SNAPSHOT_ARCHIVE_ASCII.bat\" 0935_open_confirm --refresh" >nul
schtasks /Create /F /TN "StockMonitor_V20_2_15_Snapshot_1000" /SC DAILY /ST 10:00 /TR "\"%ROOT%\RUN_V20_2_15_SNAPSHOT_ARCHIVE_ASCII.bat\" 1000_main_bucket --refresh" >nul
schtasks /Create /F /TN "StockMonitor_V20_2_15_Snapshot_1030" /SC DAILY /ST 10:30 /TR "\"%ROOT%\RUN_V20_2_15_SNAPSHOT_ARCHIVE_ASCII.bat\" 1030_divergence --refresh" >nul
schtasks /Create /F /TN "StockMonitor_V20_2_15_Snapshot_1130" /SC DAILY /ST 11:30 /TR "\"%ROOT%\RUN_V20_2_15_SNAPSHOT_ARCHIVE_ASCII.bat\" 1130_midday --refresh" >nul
schtasks /Create /F /TN "StockMonitor_V20_2_15_Snapshot_1400" /SC DAILY /ST 14:00 /TR "\"%ROOT%\RUN_V20_2_15_SNAPSHOT_ARCHIVE_ASCII.bat\" 1400_afternoon --refresh" >nul
schtasks /Create /F /TN "StockMonitor_V20_2_15_Snapshot_1430" /SC DAILY /ST 14:30 /TR "\"%ROOT%\RUN_V20_2_15_SNAPSHOT_ARCHIVE_ASCII.bat\" 1430_tail_risk --refresh" >nul
schtasks /Create /F /TN "StockMonitor_V20_2_15_Snapshot_1500" /SC DAILY /ST 15:00 /TR "\"%ROOT%\RUN_V20_2_15_SNAPSHOT_ARCHIVE_ASCII.bat\" 1500_close --refresh" >nul
schtasks /Create /F /TN "StockMonitor_V20_2_15_Snapshot_1510" /SC DAILY /ST 15:10 /TR "\"%ROOT%\RUN_V20_2_15_SNAPSHOT_ARCHIVE_ASCII.bat\" 1510_final --refresh" >nul
schtasks /Create /F /TN "StockMonitor_V20_2_15_Event_Backtest_1525" /SC DAILY /ST 15:25 /TR "\"%ROOT%\RUN_V20_2_15_SNAPSHOT_ARCHIVE_ASCII.bat\" 1525_event_backtest --crawl --event-backtest" >nul
echo Done. Automatic snapshots are installed.
echo Check status: RUN_V20_2_15_SNAPSHOT_STATUS_ASCII.bat
echo Remove tasks: UNINSTALL_V20_2_15_WINDOWS_AUTO_SNAPSHOT_TASKS_ASCII.bat
pause

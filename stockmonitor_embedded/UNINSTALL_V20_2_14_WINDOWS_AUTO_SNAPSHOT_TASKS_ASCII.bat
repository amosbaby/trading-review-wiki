@echo off
setlocal EnableExtensions
echo Removing StockMonitor V20.2.13 automatic snapshot tasks.
schtasks /Delete /F /TN "StockMonitor_V20_2_14_Snapshot_0925" >nul 2>nul
schtasks /Delete /F /TN "StockMonitor_V20_2_14_Snapshot_0935" >nul 2>nul
schtasks /Delete /F /TN "StockMonitor_V20_2_14_Snapshot_1000" >nul 2>nul
schtasks /Delete /F /TN "StockMonitor_V20_2_14_Snapshot_1030" >nul 2>nul
schtasks /Delete /F /TN "StockMonitor_V20_2_14_Snapshot_1130" >nul 2>nul
schtasks /Delete /F /TN "StockMonitor_V20_2_14_Snapshot_1400" >nul 2>nul
schtasks /Delete /F /TN "StockMonitor_V20_2_14_Snapshot_1430" >nul 2>nul
schtasks /Delete /F /TN "StockMonitor_V20_2_14_Snapshot_1500" >nul 2>nul
schtasks /Delete /F /TN "StockMonitor_V20_2_14_Snapshot_1510" >nul 2>nul
schtasks /Delete /F /TN "StockMonitor_V20_2_14_Event_Backtest_1525" >nul 2>nul
echo Done.
pause

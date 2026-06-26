@echo off
setlocal EnableExtensions
echo Removing StockMonitor V20.2.11 event backtest scheduled task.
schtasks /Delete /F /TN "StockMonitor_V20_2_11_Event_Backtest_1525" >nul 2>nul
echo Done.
pause

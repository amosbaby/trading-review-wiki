@echo off
schtasks /Delete /F /TN "StockMonitor_V20_2_11_Morning_0910" >nul 2>nul
schtasks /Delete /F /TN "StockMonitor_V20_2_11_Close_1510" >nul 2>nul
echo Removed StockMonitor V20.2.11 report tasks.
pause

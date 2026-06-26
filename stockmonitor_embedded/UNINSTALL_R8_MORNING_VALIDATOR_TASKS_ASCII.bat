@echo off
echo Uninstalling StockMonitor R8 morning validation tasks...
schtasks /Delete /TN "StockMonitor_R8_0927_MorningValidate" /F
schtasks /Delete /TN "StockMonitor_R8_0935_OpenConfirm" /F
echo Done.
pause

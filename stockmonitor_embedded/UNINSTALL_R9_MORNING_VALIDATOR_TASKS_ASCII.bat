@echo off
echo Uninstalling StockMonitor R9 morning validation tasks...
schtasks /Delete /TN "StockMonitor_R9_0927_MorningValidate" /F
schtasks /Delete /TN "StockMonitor_R9_0935_OpenConfirm" /F
echo Done.
pause

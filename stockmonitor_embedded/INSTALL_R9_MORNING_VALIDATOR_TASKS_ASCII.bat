@echo off
cd /d "%~dp0"
echo Installing StockMonitor R9 morning validation tasks...
schtasks /Create /TN "StockMonitor_R9_0927_MorningValidate" /SC WEEKLY /D MON,TUE,WED,THU,FRI /ST 09:27 /TR "powershell -NoProfile -ExecutionPolicy Bypass -File \"%CD%\RUN_R9_MORNING_VALIDATION.ps1\" -Stage 0927 -Ai 1" /F
schtasks /Create /TN "StockMonitor_R9_0935_OpenConfirm" /SC WEEKLY /D MON,TUE,WED,THU,FRI /ST 09:35 /TR "powershell -NoProfile -ExecutionPolicy Bypass -File \"%CD%\RUN_R9_MORNING_VALIDATION.ps1\" -Stage 0935 -Ai 1" /F
echo Done. Keep StockMonitor backend running at 127.0.0.1:8186 during trading hours.
pause

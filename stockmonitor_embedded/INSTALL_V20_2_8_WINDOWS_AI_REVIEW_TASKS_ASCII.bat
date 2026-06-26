@echo off
setlocal EnableExtensions
cd /d "%~dp0"
echo Installing StockMonitor V20.2.11 local AI review tasks.
echo These tasks generate local packets and markdown. They do not trade or connect to broker.
schtasks /Create /F /TN "StockMonitor_V20_2_11_AI_Morning_0910" /SC DAILY /ST 09:10 /TR "cmd /c cd /d %cd% && python -B -m stockmonitor.v20.ai_review_cli --kind morning --root %cd% --capture-slice" >nul
schtasks /Create /F /TN "StockMonitor_V20_2_11_AI_Close_1510" /SC DAILY /ST 15:10 /TR "cmd /c cd /d %cd% && python -B -m stockmonitor.v20.ai_review_cli --kind close --root %cd% --capture-slice --final --commit-signals" >nul
echo Done. Reports will be written to reports\ai_review and packets to data\ai_review_packets.
pause

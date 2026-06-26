@echo off
setlocal EnableExtensions
schtasks /Delete /F /TN "StockMonitor_V20_2_11_AI_Morning_0910" >nul 2>nul
schtasks /Delete /F /TN "StockMonitor_V20_2_11_AI_Close_1510" >nul 2>nul
echo Done. V20.2.11 AI review tasks removed.
pause

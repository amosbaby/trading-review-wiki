@echo off
setlocal EnableExtensions
chcp 65001 >nul
cd /d "%~dp0"
:menu
cls
echo ========================================================
echo Trading Review Wiki 0.8.3 + StockMonitor V20.2.18 R9
echo Stable start menu - global macro + Citi + morning validator
echo ========================================================
echo 1. Stable desktop mode R9 - recommended for live trading
echo 2. Browser mode - fallback, open http://127.0.0.1:1420/
echo 3. StockMonitor only - open http://127.0.0.1:8186/?v=202180
echo 4. Run npm install
echo 5. Check ports and key paths
echo 0. Exit
echo ========================================================
set /p choice=Choose: 
if "%choice%"=="1" call "%~dp0START_STABLE_DESKTOP_NO_FLASH_R9_ASCII.bat" & goto menu
if "%choice%"=="2" call "%~dp0START_TRW_BROWSER_AND_STOCKMONITOR_ASCII.bat" & goto menu
if "%choice%"=="3" call "%~dp0START_STOCKMONITOR_ONLY_ASCII.bat" & goto menu
if "%choice%"=="4" call npm install & pause & goto menu
if "%choice%"=="5" goto check
if "%choice%"=="0" exit /b 0
goto menu
:check
echo.
echo Root: %cd%
if exist package.json (echo [OK] package.json) else (echo [MISS] package.json)
if exist src-tauri\tauri.conf.json (echo [OK] src-tauri\tauri.conf.json) else (echo [MISS] src-tauri\tauri.conf.json)
if exist stockmonitor_embedded\stockmonitor\v20\app_server.py (echo [OK] StockMonitor app_server) else (echo [MISS] StockMonitor app_server)
if exist .protoc\bin\protoc.exe (echo [OK] built-in protoc) else (echo [MISS] built-in protoc)
if exist START_STABLE_DESKTOP_NO_FLASH_R9_ASCII.bat (echo [OK] stable desktop R9 script) else (echo [MISS] stable desktop R9 script)
if exist dist\index.html (echo [OK] dist built) else (echo [INFO] dist not built yet; option 1 will build it)
echo.
echo Ports currently listening:
netstat -ano | findstr ":1420"
netstat -ano | findstr ":8186"
echo.
pause
goto menu

@echo off
setlocal EnableExtensions
chcp 65001 >nul
cd /d "%~dp0"
set PATH=%~dp0.protoc\bin;%PATH%
set PROTOC=%~dp0.protoc\bin\protoc.exe
set SM_NO_BROWSER=1
set TRW_STABLE_DESKTOP=1
set TRW_DISABLE_HMR=1
set BROWSER=none
echo ========================================================
echo Trading Review Wiki stable desktop mode R3
echo No Vite HMR. No dev-server hot reload. No page flashing.
echo This mode builds the frontend once, then runs the Tauri shell.
echo Keep the opened CMD windows running while using the app.
echo ========================================================
echo.
if not exist node_modules (
  echo [INFO] node_modules not found. Running npm install first...
  call npm install
  if errorlevel 1 (
    echo [ERROR] npm install failed.
    pause
    exit /b 1
  )
)
if exist "%PROTOC%" (
  echo [OK] protoc found: %PROTOC%
) else (
  echo [WARN] protoc not found at %PROTOC%
)
echo.
echo [INFO] Starting StockMonitor backend without opening browser...
start "StockMonitor V20.2.18 Backend" "%~dp0START_STOCKMONITOR_ONLY_ASCII.bat"
echo.
echo [INFO] Building frontend production files. First run may take 1-3 minutes...
call npm run build
if errorlevel 1 (
  echo [ERROR] npm run build failed.
  pause
  exit /b 1
)
echo.
echo [INFO] Starting Tauri desktop shell from built frontend. No HMR will run.
cd /d "%~dp0src-tauri"
cargo run --no-default-features --color always --
pause

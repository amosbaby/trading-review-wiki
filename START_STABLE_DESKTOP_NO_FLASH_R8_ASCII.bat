@echo off
setlocal EnableExtensions
chcp 65001 >nul
cd /d "%~dp0"
set ROOT=%~dp0
set PATH=%ROOT%.protoc\bin;%PATH%
set PROTOC=%ROOT%.protoc\bin\protoc.exe
set SM_NO_BROWSER=1
set BROWSER=none
set TRW_STABLE_DESKTOP=1
set TRW_DISABLE_HMR=1

echo ========================================================
echo Trading Review Wiki + StockMonitor R8 Morning Validator + Knowledge Hub Stable Desktop
echo Morning validator: 9:27 auction promotion + 9:35 open confirmation + knowledge hub bridge.
echo ========================================================
echo Root: %ROOT%
echo.
if not exist package.json (
  echo [ERROR] package.json not found. Current path: %cd%
  pause
  exit /b 1
)
if exist "%PROTOC%" (
  echo [OK] Built-in protoc: %PROTOC%
) else (
  echo [WARN] Built-in protoc not found: %PROTOC%
)
if not exist node_modules\vite (
  echo [INFO] node_modules not found or incomplete. Running npm install...
  call npm install
  if errorlevel 1 (
    echo [ERROR] npm install failed.
    pause
    exit /b 1
  )
)

echo.
echo [INFO] Starting StockMonitor backend on 127.0.0.1:8186 without opening browser...
start "StockMonitor Backend 8186" /D "%ROOT%" cmd /k "set SM_NO_BROWSER=1&&call START_STOCKMONITOR_ONLY_ASCII.bat"
call "%ROOT%WAIT_FOR_STOCKMONITOR_8186_ASCII.bat"

echo.
echo [INFO] Building stable frontend files...
call npm run build
if errorlevel 1 (
  echo [ERROR] npm run build failed.
  pause
  exit /b 1
)
if not exist dist\index.html (
  echo [ERROR] dist\index.html not found after build.
  pause
  exit /b 1
)

echo.
echo [INFO] Starting static preview server on 127.0.0.1:1420. No HMR.
start "TRW Static Preview 1420" /D "%ROOT%" cmd /k "npx vite preview --host 127.0.0.1 --port 1420 --strictPort"
call "%ROOT%WAIT_FOR_TRW_PREVIEW_1420_ASCII.bat"
if errorlevel 1 (
  pause
  exit /b 1
)

echo.
echo [INFO] Starting Tauri desktop shell. It will load http://127.0.0.1:1420 from static preview.
echo [INFO] Keep this window and the preview/backend windows open while using the app.
cd /d "%ROOT%src-tauri"
cargo run --no-default-features --color always --
pause

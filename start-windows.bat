@echo off
REM Trading Review Wiki - one-click start (Windows)
REM Part 1: check & install dependencies   Part 2: launch the desktop app
REM Double-click to run, or run from a terminal: start-windows.bat
setlocal EnableExtensions
chcp 65001 >nul
cd /d "%~dp0"

echo ================================================================
echo  Trading Review Wiki - one-click start (Windows)
echo ================================================================
echo.
echo --- Part 1: check ^& install dependencies ---

REM ----- Node.js -----
where node >nul 2>&1
if errorlevel 1 (
  echo [install] Node.js via winget...
  winget install -e --id OpenJS.NodeJS.LTS --accept-source-agreements --accept-package-agreements
  if errorlevel 1 (
    echo [need] Please install Node.js 20+ from https://nodejs.org then re-run this script.
    pause & exit /b 1
  )
  set "NEEDS_RESTART=1"
) else (
  echo [OK] Node.js
)

REM ----- Rust (Tauri backend) -----
where cargo >nul 2>&1
if errorlevel 1 (
  echo [install] Rust via winget...
  winget install -e --id Rustlang.Rustup --accept-source-agreements --accept-package-agreements
  if errorlevel 1 (
    echo [need] Please install Rust from https://rustup.rs then re-run this script.
    pause & exit /b 1
  )
  set "PATH=%USERPROFILE%\.cargo\bin;%PATH%"
  set "NEEDS_RESTART=1"
) else (
  echo [OK] Rust
)

REM ----- protoc (required by the LanceDB build) -----
where protoc >nul 2>&1
if errorlevel 1 (
  if exist "%~dp0.protoc\bin\protoc.exe" (
    set "PATH=%~dp0.protoc\bin;%PATH%"
    set "PROTOC=%~dp0.protoc\bin\protoc.exe"
    echo [OK] bundled protoc ^(.protoc\bin^)
  ) else (
    echo [install] protobuf via winget...
    winget install -e --id Google.Protobuf --accept-source-agreements --accept-package-agreements
    if errorlevel 1 (
      echo [need] Please install protoc:  winget install Google.Protobuf   ^(or: choco install protoc^)
      echo        then re-run this script.
      pause & exit /b 1
    )
    set "NEEDS_RESTART=1"
  )
) else (
  echo [OK] protoc
)

REM ----- Python 3 (StockMonitor market-data backend) -----
set "PYBIN="
where python >nul 2>&1 && set "PYBIN=python"
if not defined PYBIN (
  where py >nul 2>&1 && set "PYBIN=py -3"
)
if not defined PYBIN (
  echo [install] Python 3 via winget...
  winget install -e --id Python.Python.3.12 --accept-source-agreements --accept-package-agreements
  if errorlevel 1 (
    echo [need] Please install Python 3 from https://python.org then re-run this script.
    pause & exit /b 1
  )
  set "PYBIN=python"
  set "NEEDS_RESTART=1"
) else (
  echo [OK] Python
)

if defined NEEDS_RESTART (
  echo.
  echo [restart] Some tools were just installed. CLOSE this window and run start-windows.bat
  echo           again so the updated PATH takes effect.
  pause & exit /b 0
)

REM StockMonitor deps go into an isolated venv; the app is told to use it via TRW_STOCKMONITOR_PYTHON
if exist "stockmonitor_embedded\requirements.txt" (
  if not exist "stockmonitor_embedded\.venv" (
    echo [setup] creating Python venv for StockMonitor...
    %PYBIN% -m venv stockmonitor_embedded\.venv
  )
  echo [install] StockMonitor Python deps...
  "stockmonitor_embedded\.venv\Scripts\python.exe" -m pip install -q -r stockmonitor_embedded\requirements.txt
  if errorlevel 1 (
    echo [warn] StockMonitor deps install failed - Wiki still works, market feature may be unavailable.
  ) else (
    set "TRW_STOCKMONITOR_PYTHON=%~dp0stockmonitor_embedded\.venv\Scripts\python.exe"
    echo [OK] StockMonitor deps ready
  )
)

REM ----- frontend deps -----
if exist node_modules (
  echo [OK] node_modules
) else (
  echo [install] frontend deps ^(npm install^)...
  call npm install
  if errorlevel 1 ( echo [error] npm install failed & pause & exit /b 1 )
)

echo.
echo --- Part 2: launch desktop app ---
echo Running "npm run tauri dev" ^(first Rust compile is slow, please wait^).
echo StockMonitor backend ^(port 8186^) is auto-started by the app on demand.
echo Close: press Ctrl+C in this window.
echo ================================================================
call npm run tauri dev
pause

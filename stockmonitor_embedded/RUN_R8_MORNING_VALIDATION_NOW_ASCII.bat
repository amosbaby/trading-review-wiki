@echo off
cd /d "%~dp0"
echo Running R8 morning validation now...
powershell -NoProfile -ExecutionPolicy Bypass -File "%CD%\RUN_R8_MORNING_VALIDATION.ps1" -Stage 0927 -Ai 1
pause

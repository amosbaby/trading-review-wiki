@echo off
cd /d "%~dp0"
echo Running R9 morning validation now...
powershell -NoProfile -ExecutionPolicy Bypass -File "%CD%\RUN_R9_MORNING_VALIDATION.ps1" -Stage 0927 -Ai 1
pause

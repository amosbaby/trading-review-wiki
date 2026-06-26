@echo off
setlocal EnableExtensions
cd /d "%~dp0"
set SM_PORT=8186
python -B scripts\audit_v20_2_8.py
pause

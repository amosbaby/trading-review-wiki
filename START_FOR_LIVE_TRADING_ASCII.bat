@echo off
setlocal EnableExtensions
chcp 65001 >nul
cd /d "%~dp0"
echo ========================================================
echo START FOR LIVE TRADING - R9 global macro Citi stable desktop
echo This runs StockMonitor backend + static Wiki preview + Tauri desktop.
echo ========================================================
call "%~dp0START_STABLE_DESKTOP_NO_FLASH_R9_ASCII.bat"

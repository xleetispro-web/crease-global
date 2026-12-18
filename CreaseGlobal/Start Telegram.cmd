@echo off
setlocal
cd /d "%~dp0" || goto fail
set "CREASE_DATA="
if not exist "private\crease.db" goto missing
"runtime\python.exe" -B install.py --verify
if errorlevel 1 goto fail
echo Starting the approved Telegram reader. Press Ctrl+C to stop.
"runtime\python.exe" -B telegram_bot.py
if errorlevel 1 goto fail
exit /b 0
:missing
echo Start Crease locally first. See ACTIVATION_TELEGRAM.md for private access.
:fail
echo Telegram reader stopped. No credentials are displayed.
if not defined CREASE_TELEGRAM_TOKEN pause
exit /b 1

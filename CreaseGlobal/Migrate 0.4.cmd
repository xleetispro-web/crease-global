@echo off
setlocal
cd /d "%~dp0" || exit /b 1
set "CREASE_DATA="
echo Stop the old Crease monitor, scheduled jobs and Telegram reader. Keep a separate backup.
"runtime\python.exe" -B upgrade05.py
if errorlevel 1 goto failed
pause
exit /b 0
:failed
echo The source folder was left in place.
pause
exit /b 1

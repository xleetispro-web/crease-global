@echo off
setlocal
set "CREASE_DATA="
cd /d "%~dp0" || exit /b 1
"runtime\python.exe" -B offsite38.py
if errorlevel 1 goto fail
pause
exit /b 0
:fail
pause
exit /b 1

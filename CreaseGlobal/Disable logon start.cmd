@echo off
setlocal
set "CREASE_DATA="
cd /d "%~dp0" || exit /b 1
echo This stops the monitored instance and removes its logon task.
"%SystemRoot%\System32\choice.exe" /m "Disable Crease Global automatic startup"
if not "%errorlevel%"=="1" exit /b
"runtime\python.exe" -B supervisor.py disable
pause

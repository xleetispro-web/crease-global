@echo off
setlocal
set "CREASE_DATA="
cd /d "%~dp0" || goto fail
"runtime\python.exe" -B supervisor.py recover
if errorlevel 1 goto fail
pause
exit /b 0
:fail
echo Operation stopped. Read the message above and consult DEPLOYMENT.md.
pause
exit /b 1

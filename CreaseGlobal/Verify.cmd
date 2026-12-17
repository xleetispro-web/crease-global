@echo off
setlocal
set "CREASE_DATA="
cd /d "%~dp0" || goto fail
"runtime\python.exe" -B bootstrap.py --test
if errorlevel 1 goto fail
pause
exit /b 0
:fail
echo Checks failed. Keep this installation offline. See SETUP.md.
pause
exit /b 1

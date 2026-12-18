@echo off
setlocal
set "CREASE_DATA="
cd /d "%~dp0" || goto fail
"runtime\python.exe" -B bootstrap.py --check
if errorlevel 1 goto fail
pause
exit /b 0
:fail
echo Check failed. Use a fresh folder and both matching release archives.
pause
exit /b 1

@echo off
setlocal
set "CREASE_DATA="
cd /d "%~dp0" || exit /b 1
if /I "%~1"=="setup" goto setup
if /I "%~1"=="recover" goto recover
if /I "%~1"=="unlock" goto unlock
start "" "%~dp0runtime\pythonw.exe" -B "%~dp0shield41.py"
exit /b
:setup
"%~dp0runtime\python.exe" -B "%~dp0shield41.py" setup
exit /b
:recover
"%~dp0runtime\python.exe" -B "%~dp0shield41.py" recover
exit /b
:unlock
"%~dp0runtime\python.exe" -B "%~dp0shield41.py" unlock
exit /b

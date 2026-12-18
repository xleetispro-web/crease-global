@echo off
setlocal
set "CREASE_DATA="
cd /d "%~dp0" || exit /b 1
start "" "%~dp0runtime\pythonw.exe" -B "%~dp0owner_password.py"

@echo off
setlocal
set "CREASE_DATA="
cd /d "%~dp0" || exit /b 1
echo Optional. Adds a private Windows logon task for this account. No remote access.
"%SystemRoot%\System32\choice.exe" /m "Turn on automatic startup at sign-in"
if not "%errorlevel%"=="1" exit /b
"runtime\python.exe" -B supervisor.py enable
pause

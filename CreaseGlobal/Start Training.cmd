@echo off
setlocal
set "CREASE_DATA="
set "CREASE_OFFLINE=1"
cd /d "%~dp0" || goto fail
if not exist "runtime\python.exe" goto fail
if not exist "private\crease.db" goto fail
"runtime\python.exe" -B -c "import bootstrap;bootstrap.verify_app()" || goto fail
"%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe" -NoProfile -STA -ExecutionPolicy RemoteSigned -File "%~dp0manager35.ps1"
if errorlevel 1 goto fail
exit /b 0
:fail
echo Start the installed app once under its Windows owner first. Check integrity and script policy.
pause
exit /b 1

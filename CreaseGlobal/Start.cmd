@echo off
setlocal
set "CREASE_DATA="
cd /d "%~dp0" || goto fail
if not exist "runtime\python.exe" (
  echo Extract the complete Windows ZIP first. See SETUP.md.
  goto fail
)
"runtime\python.exe" -B bootstrap.py
if errorlevel 1 goto fail
if not exist "private" mkdir "private"
if not exist "private\" goto fail
"%SystemRoot%\System32\icacls.exe" "private" /inheritance:r /grant:r "%USERDOMAIN%\%USERNAME%:(OI)(CI)F" >nul
if errorlevel 1 (
  echo Cannot secure storage. Use a writable local NTFS folder under your own account.
  goto fail
)
echo Starting private monitoring. Press Ctrl+C in this window to stop.
"runtime\python.exe" -B supervisor.py foreground
if errorlevel 1 goto fail
exit /b 0
:fail
echo Start stopped. Keep this window open to read the message above.
pause
exit /b 1

@echo off
setlocal
set "CREASE_DATA="
set "APP=%~dp0"
if not exist "%APP%runtime\pythonw.exe" set "APP=%~dp0..\"
cd /d "%APP%" || goto fail
if not exist "%APP%runtime\pythonw.exe" goto fail
if not exist "%~dp0owner_access.py" goto fail
start "" "%APP%runtime\pythonw.exe" -B "%~dp0owner_access.py" signin
exit /b
:fail
echo Open this tool beside the original CreaseGlobal installation.
pause
exit /b 1

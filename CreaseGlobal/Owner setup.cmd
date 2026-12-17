@echo off
setlocal
cd /d "%~dp0"
set "CREASE_DATA="
echo Crease Global - protected activation. Complete each launch gate first.
echo 1  Prepare startup task on approved server
echo 2  Configure separate public HTTPS host
echo 3  Configure authorized SMTP and verify sender
echo 4  Approved merchant configuration
echo 5  Exit
choice /C 12345 /N /M "Select a task (1-5) "
if errorlevel 5 exit /b
if errorlevel 4 goto merchant
if errorlevel 3 goto mail
if errorlevel 2 goto site
runtime\python.exe -B boot40.py
goto done
:site
runtime\python.exe -B beta_edge.py
goto done
:mail
runtime\python.exe -B public35.py
goto done
:merchant
runtime\python.exe -B accounts40.py
:done
pause

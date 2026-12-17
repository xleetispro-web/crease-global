@echo off
setlocal
set "CREASE_DATA="
cd /d "%~dp0" || exit /b 1
set "PS=%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe"
set "PY=%~dp0runtime\python.exe"
if not exist "%PY%" exit /b 1
echo Crease Global ^| Windows Server
echo Follow HOSTING43.md in a separate, dedicated installation.
echo.
echo Standard Windows service identity
echo  1  Readiness report (no changes)
echo  2  Mark this dedicated server as inference only
echo  3  Configure private TLS
echo  4  Prepare a dedicated customer HTTPS binding
echo  5  Verify email delivery
echo  6  Enroll authenticator and recovery codes
echo  7  Review and approve public beta
echo  8  Configure an already authorized merchant
echo  9  Review and approve commercial service
echo  P  Pause public admissions
echo.
echo Windows administrator only
echo  R  Register this service with boot recovery and internal port protection
echo  S  Restart this service
echo  H  Add the dedicated, program-scoped HTTPS rule
echo  Q  Quit
"%SystemRoot%\System32\choice.exe" /C 123456789PRSHQ /N /M "Select one action > "
set "SEL=%errorlevel%"
if "%SEL%"=="14" exit /b 0
if "%SEL%"=="13" goto https
if "%SEL%"=="12" goto restart
if "%SEL%"=="11" goto register
if "%SEL%"=="10" goto pausePublic
if "%SEL%"=="9" goto commercial
if "%SEL%"=="8" goto merchant
if "%SEL%"=="7" goto beta
if "%SEL%"=="6" goto factor
if "%SEL%"=="5" goto mail
if "%SEL%"=="4" goto public
if "%SEL%"=="3" goto private
if "%SEL%"=="2" goto role
if not "%SEL%"=="1" exit /b 1
"%PY%" -B launch43.py check
goto end
:role
"%PS%" -NoProfile -File ".\Hosting43.ps1" -Action ServerRole
goto end
:private
"%PY%" -B tls_settings.py enable
goto end
:public
"%PY%" -B beta_edge.py
goto end
:mail
"%PY%" -B public35.py
goto end
:factor
call "Owner security.cmd" setup
goto end
:beta
"%PY%" -B launch43.py beta
goto end
:merchant
"%PY%" -B accounts40.py
goto end
:commercial
"%PY%" -B launch43.py commercial
goto end
:pausePublic
"%PY%" -B launch43.py pause
goto end
:register
"%PS%" -NoProfile -File ".\Hosting43.ps1" -Action Register
goto end
:restart
"%PS%" -NoProfile -File ".\Hosting43.ps1" -Action Restart
goto end
:https
"%PS%" -NoProfile -File ".\Hosting43.ps1" -Action OpenHttps
:end
set "RC=%errorlevel%"
if not "%RC%"=="0" echo Operation held. Review HOSTING43.md and the checks above.
pause
exit /b %RC%

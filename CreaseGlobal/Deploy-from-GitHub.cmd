@echo off
setlocal EnableExtensions DisableDelayedExpansion
set "ROOT=%~dp0"
set "GH=%ProgramFiles%\GitHub CLI\gh.exe"
set "REPO=xleetispro-web/crease-global"
set "TAG=v20.23"
set "BASE=%LOCALAPPDATA%\CreaseGlobal-20.23-Server"
if /I "%~1"=="--check" goto fetch
if exist "%BASE%\" goto existing
:fetch
set "CACHE=%LOCALAPPDATA%\CreaseRelease-%TAG%"
if not exist "%CACHE%\" mkdir "%CACHE%" || goto fail
call :obtain CreaseGlobal-ServerSetup.exe 81116209f6798311a3be2dff195bbb01cc2f92b78003e9b66c792d10cd24c98f || goto fail
call :obtain CreaseGlobal-Data.zip e14689ac85ea1d50a29cae07abc0c3fcf26e77ebbc811b3e4e21dcbdbb4c1adc || goto fail
call :obtain pitch-profiles.sqlite 7444381c4d296fe06c1fe1e06d00191447c0185150dd74573b80bc7bd9a773e3 || goto fail
echo Release inputs verified.
if /I "%~1"=="--check" exit /b 0
"%CACHE%\CreaseGlobal-ServerSetup.exe"
if errorlevel 1 goto fail
if not exist "%BASE%\Deploy43.cmd" goto fail
echo Staged. Complete protected setup through Deploy43.cmd in the new server directory.
exit /b 0
:obtain
if exist "%CACHE%\%~1" goto verify
if exist "%ROOT%%~1" (
  copy /b /-y "%ROOT%%~1" "%CACHE%\%~1" <nul >nul || exit /b 1
) else (
  if not exist "%GH%" exit /b 1
  "%GH%" release download "%TAG%" --repo "%REPO%" --pattern "%~1" --dir "%CACHE%" || exit /b 1
)
:verify
"%SystemRoot%\System32\certutil.exe" -hashfile "%CACHE%\%~1" SHA256 | "%SystemRoot%\System32\findstr.exe" /i /x "%~2" >nul
exit /b %errorlevel%
:existing
echo This release is already staged. No previous installation will be overwritten.
echo Use the signed update workflow for an existing server.
pause
exit /b 2
:fail
echo Deployment held. Check the release hashes and authenticated GitHub access.
echo The offline option requires the three original files beside this script.
if /I not "%~1"=="--check" pause
exit /b 1

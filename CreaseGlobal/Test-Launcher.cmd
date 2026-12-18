@echo off
setlocal EnableExtensions DisableDelayedExpansion
set "LAB=%TEMP%\CreaseTest-%RANDOM%-%RANDOM%"
mkdir "%LAB%" || exit /b 1
set "LOCALAPPDATA=%LAB%"
set "ProgramFiles=%LAB%"
copy /b "%~dp0Deploy-from-GitHub.cmd" "%LAB%\Deploy.cmd" >nul || exit /b 1
call "%LAB%\Deploy.cmd" --check
if not "%errorlevel%"=="1" exit /b 1
echo PASS missing offline files
> "%LAB%\CreaseGlobal-ServerSetup.exe" echo invalid
call "%LAB%\Deploy.cmd" --check
if not "%errorlevel%"=="1" exit /b 1
if not exist "%LAB%\CreaseRelease-v20.23\CreaseGlobal-ServerSetup.exe" exit /b 1
echo PASS invalid installer
mkdir "%LAB%\CreaseGlobal-20.23-Server" || exit /b 1
call "%LAB%\Deploy.cmd" <nul
if not "%errorlevel%"=="2" exit /b 1
echo PASS existing installation
del "%LAB%\CreaseRelease-v20.23\CreaseGlobal-ServerSetup.exe" "%LAB%\CreaseGlobal-ServerSetup.exe" "%LAB%\Deploy.cmd"
rmdir "%LAB%\CreaseRelease-v20.23"
rmdir "%LAB%\CreaseGlobal-20.23-Server"
rmdir "%LAB%" || exit /b 1
exit /b 0

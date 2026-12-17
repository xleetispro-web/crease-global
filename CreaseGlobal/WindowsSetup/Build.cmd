@echo off
setlocal
if "%~1"=="" exit /b 2
set "D=%~f1"
set "CSC=%SystemRoot%\Microsoft.NET\Framework64\v4.0.30319\csc.exe"
if not exist "%CSC%" exit /b 3
if exist "%D%\CreaseGlobal-ServerSetup.exe" exit /b 4
"%CSC%" /nologo /platform:x64 /target:exe /optimize+ /reference:System.IO.Compression.dll /reference:System.Management.dll "/resource:%D%\CreaseGlobal-Windows-x64.zip,app" "/resource:%D%\Windows-20.23-signature.json,Windows-20.23-signature.json" "/resource:%D%\SHA256SUMS.txt,SHA256SUMS.txt" "/resource:%~dp0CheckPayload.py,CheckPayload.py" "/out:%D%\CreaseGlobal-ServerSetup.exe" "%~dp0ServerSetup.cs"
if errorlevel 1 exit /b 5
"%D%\CreaseGlobal-ServerSetup.exe" --rehearse
exit /b %errorlevel%

@echo off
set "CREASE_DATA="
cd /d "%~dp0"
runtime\python.exe -B vault.py
if errorlevel 1 pause

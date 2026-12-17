@echo off
set "CREASE_DATA="
cd /d "%~dp0"
runtime\python.exe -B restore.py
pause



@echo off
setlocal
cd /d "%~dp0"
"runtime\python.exe" server.py --open-admin
pause

@echo off
cd /d "%~dp0"
python tools\sync_git.py
echo.
pause

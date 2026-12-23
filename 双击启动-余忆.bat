@echo off
cd /d "%~dp0"
where python >nul 2>&1
if %errorlevel%==0 (
    python -u main.py
    if errorlevel 1 pause
    goto :eof
)
where py >nul 2>&1
if %errorlevel%==0 (
    py -3 -u main.py
    if errorlevel 1 pause
    goto :eof
)
if exist "mobile\余忆-手机横屏版.html" (
    start "" "mobile\余忆-手机横屏版.html"
    goto :eof
)
echo Python not found. Please install Python 3 or run main.py in PyCharm.
pause

@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo 正在启动《余忆》V0.7（自动适配本机环境）...
where python >nul 2>&1
if %errorlevel%==0 (
    python main.py
    goto :eof
)
if exist "mobile\余忆-手机横屏版.html" (
    echo 未检测到 Python，直接用系统浏览器启动离线单文件版...
    start "" "mobile\余忆-手机横屏版.html"
) else (
    echo 未找到 Python 或离线页面，请用 PyCharm 运行 main.py。
    pause
)

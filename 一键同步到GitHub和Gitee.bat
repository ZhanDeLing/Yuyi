@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo === 1/4 重新生成 GitHub Pages 轻量在线入口 index.html ===
python mobile\build_pages.py
echo.
echo === 2/4 提交本地最新改动 ===
git add .
git commit -m "Update Yuyi assets and scripts" 2>nul
echo.
echo === 3/4 推送到 Gitee（国内直连） ===
git push -u gitee main
echo.
echo === 4/4 推送到 GitHub ===
REM Windows Git 登录管理器不支持 socks5h:// 代理，改用常见 HTTP 代理端口 10809（若失败可改为你的代理 HTTP 端口）
git -c http.https://github.com.proxy=http://127.0.0.1:10809 push -u origin main
if errorlevel 1 (
    echo.
    echo 提示：10809 端口未连通，正在尝试直连推送 GitHub...
    git -c http.https://github.com.proxy= push -u origin main
)
echo.
echo 全部操作已结束，请查看上方推送结果！
pause

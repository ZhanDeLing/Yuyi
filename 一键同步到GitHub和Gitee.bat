@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo === 1/3 重新生成 GitHub Pages 轻量在线入口 index.html ===
python mobile\build_pages.py
echo.
echo === 2/3 提交本地最新改动 ===
git add .
git commit -m "Update Yuyi assets and scripts" 2>nul
echo.
echo === 3/3 同步推送到 GitHub (origin) 与 Gitee (gitee) ===
git push -u origin main
git push -u gitee main
echo.
echo 同步完成！
pause

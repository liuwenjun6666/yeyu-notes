@echo off
setlocal
cd /d "%~dp0"

start "" /b powershell -NoProfile -WindowStyle Hidden -Command "Start-Sleep -Seconds 2; Start-Process 'http://127.0.0.1:8790'"

echo.
echo   页屿笔记正在启动...
echo   浏览器地址: http://127.0.0.1:8790
echo   按 Ctrl+C 停止服务
echo.

py server.py
if errorlevel 1 (
  echo.
  echo 启动失败，请确认已经安装 Python 3。
  pause
)

@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo 正在启动《堕天特区Ventangle规则书》本地预览服务...
echo 浏览器将自动打开 http://127.0.0.1:8765/index.htm
echo 按 Ctrl+C 可停止服务。
python tools\preview_server.py 8765
pause

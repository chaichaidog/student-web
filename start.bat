@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo 正在啟動「拾光札記」個人部落格伺服器...
echo 請在瀏覽器開啟：http://127.0.0.1:5000
echo.
".venv\Scripts\python.exe" app.py
pause

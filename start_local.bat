@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo Dang khoi dong Chinese Learning App (Local)...
python server.py
if errorlevel 1 (
    echo.
    echo [LOI] Khong tim thay Python hoac server bi dung.
    echo Hay cai Python 3 tai https://www.python.org/downloads/ (tick "Add Python to PATH").
    pause
)

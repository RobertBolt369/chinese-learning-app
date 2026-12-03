@echo off
chcp 65001 >nul
cd /d "%~dp0"

where python >nul 2>nul
if errorlevel 1 (
    echo [LOI] Chua cai Python 3. Tai tai https://www.python.org/downloads/
    pause
    exit /b 1
)

where cloudflared >nul 2>nul
if errorlevel 1 (
    echo [HUONG DAN] Chua co cloudflared de publish ra mang ngoai.
    echo Ban co the cai nhanh bang lenh PowerShell:
    echo     winget install Cloudflare.cloudflared
    echo Sau do mo lai file start_public.bat nay!
    pause
    exit /b 1
)

echo Dang bat server local o nen...
start "Chinese App Server" /min python server.py
timeout /t 2 >nul

echo Dang tao link HTTPS public qua Cloudflare Tunnel...
echo Copy link co duoi https://....trycloudflare.com ben duoi de mo tren dien thoai (4G/Wi-Fi bat ky)!
echo.
cloudflared tunnel --protocol http2 --url http://localhost:8765

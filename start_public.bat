@echo off
chcp 65001 >nul
title Component Finder - Phone / Public Access
cd /d "%~dp0"

set "PY_EXE=%LOCALAPPDATA%\Python\bin\python.exe"
if not exist "%PY_EXE%" set "PY_EXE=python"

echo ============================================================
echo  Component Finder - share with phones
echo ============================================================
echo.
if "%APP_ACCESS_CODE%"=="" set /p APP_ACCESS_CODE=Choose a password for the website (phones will ask for it): 
echo.
echo [Same Wi-Fi] Phones on the same Wi-Fi can open:  http://YOUR-PC-IP:8000
echo              Your PC IP address is shown below (IPv4):
ipconfig | findstr /i "IPv4"
echo.

where cloudflared >nul 2>nul
if %errorlevel%==0 (
  echo [Internet] Starting a public link with Cloudflare Tunnel...
  echo            Look for a https://xxxx.trycloudflare.com address in the new window.
  start "Cloudflare Tunnel" cloudflared tunnel --url http://127.0.0.1:8000
) else (
  echo [Internet] For a link that works anywhere, install Cloudflare Tunnel once:
  echo            winget install --id Cloudflare.cloudflared
  echo            then run this file again.
)
echo.
echo When the browser asks for login: any username + the password above.
echo Keep this window open. Press Ctrl+C to stop.
echo.
"%PY_EXE%" -m uvicorn app:app --host 0.0.0.0 --port 8000
pause

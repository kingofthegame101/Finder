@echo off
title Machine Component Finder
cd /d "%~dp0"

set "PY_EXE=%LOCALAPPDATA%\Python\bin\python.exe"
if not exist "%PY_EXE%" set "PY_EXE=python"

echo Starting Machine Component Finder at http://127.0.0.1:8000 ...
echo Keep this window open while using the website. Press Ctrl+C to stop.
echo.

start "" "http://127.0.0.1:8000"
"%PY_EXE%" -m uvicorn app:app --host 127.0.0.1 --port 8000
pause

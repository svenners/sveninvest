@echo off
title SvenInvest Portfolio Tracker
cd /d "%~dp0"

echo ========================================================
echo               SvenInvest Portfolio Tracker              
echo          Bitpanda + Interactive Brokers Combined        
echo ========================================================
echo.

if not exist ".venv\Scripts\python.exe" (
    echo Virtual environment not found. Setting up...
    if exist "C:\Users\Svenners\AppData\Local\Programs\Python\Python312-arm64\python.exe" (
        "C:\Users\Svenners\AppData\Local\Programs\Python\Python312-arm64\python.exe" -m venv .venv
    ) else (
        py -3.12 -m venv .venv
    )
    .\.venv\Scripts\python.exe -m pip install -r requirements.txt
)


echo Starting SvenInvest server at http://localhost:8000 ...
echo Press Ctrl+C to stop.
echo.

start "" http://localhost:8000
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
pause

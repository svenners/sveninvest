# SvenInvest PowerShell Launcher
$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $ScriptDir

Write-Host "========================================================" -ForegroundColor Cyan
Write-Host "              SvenInvest Portfolio Tracker              " -ForegroundColor White
Write-Host "         Bitpanda + Interactive Brokers Combined        " -ForegroundColor Green
Write-Host "========================================================" -ForegroundColor Cyan
Write-Host ""

$PyExe = Join-Path $ScriptDir ".venv\Scripts\python.exe"
if (-not (Test-Path $PyExe)) {
    Write-Host "Creating virtual environment..." -ForegroundColor Yellow
    & "C:\Users\Svenners\AppData\Local\Programs\Python\Python312-arm64\python.exe" -m venv .venv
    & $PyExe -m pip install -r requirements.txt
}

Write-Host "Starting SvenInvest server at http://localhost:8000 ..." -ForegroundColor Green
Start-Process "http://localhost:8000"
& $PyExe -m uvicorn app.main:app --host 127.0.0.1 --port 8000

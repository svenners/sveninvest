@echo off
echo Packaging SvenInvest updates...
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" (
    .\.venv\Scripts\python.exe scripts\bundle_zip.py
) else (
    python scripts\bundle_zip.py
)
echo.
echo ========================================================
echo Done! Updated package created at:
echo   C:\Users\Svenners\Documents\sveninvest.zip
echo ========================================================
pause


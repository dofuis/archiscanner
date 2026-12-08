@echo off
cd /d "%~dp0"
py app.py
if errorlevel 1 (
    echo.
    echo ArchiScanner could not start or exited with an error.
    pause
    exit /b 1
)

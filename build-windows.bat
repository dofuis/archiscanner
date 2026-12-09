@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    py -3.12 -m venv .venv
    if errorlevel 1 exit /b 1
)
".venv\Scripts\python.exe" -m pip install --disable-pip-version-check -r requirements.txt PyInstaller==6.22.0
if errorlevel 1 exit /b 1
powershell -NoProfile -ExecutionPolicy Bypass -File "prepare-tesseract.ps1"
if errorlevel 1 exit /b 1
".venv\Scripts\python.exe" -m PyInstaller --noconfirm --name ArchiScanner --onefile --windowed --icon "assets\archiscanner.png" --add-data "assets;assets" --add-data "build\vendor\tesseract;tesseract" --hidden-import keyring.backends.Windows app.py
if errorlevel 1 exit /b 1
echo Windows build is ready in dist\ArchiScanner.exe

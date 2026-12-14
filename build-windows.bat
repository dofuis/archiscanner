@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    py -3.12 -m venv .venv
    if errorlevel 1 goto failed
)
".venv\Scripts\python.exe" -m pip install --disable-pip-version-check -r requirements.txt PyInstaller==6.22.0
if errorlevel 1 goto failed
powershell -NoProfile -ExecutionPolicy Bypass -File "prepare-tesseract.ps1"
if errorlevel 1 goto failed
".venv\Scripts\python.exe" -m PyInstaller --noconfirm --clean --name Dorganizer --onedir --windowed --icon "assets\dorganizer.ico" --add-data "assets;assets" --add-data "dosoft;dosoft" --add-data "build\vendor\tesseract;tesseract" --hidden-import keyring.backends.Windows --hidden-import customtkinter --collect-all customtkinter --hidden-import keyboard --hidden-import win32gui --hidden-import win32api --hidden-import win32con --hidden-import win32process --hidden-import win32com.propsys --hidden-import logging.handlers --hidden-import pywintypes --hidden-import pythoncom --hidden-import tkinter --hidden-import tkinter.messagebox --hidden-import PIL.ImageTk --hidden-import pystray --hidden-import pygame --hidden-import winsdk.windows.ui.notifications.management --hidden-import winsdk.windows.ui.notifications app.py
if errorlevel 1 goto failed
if not exist "dist\Dorganizer\browser-extension" mkdir "dist\Dorganizer\browser-extension"
for %%F in (manifest.json options.html options.js service-worker.js dorganizer.png) do (
    copy /Y "browser-extension\%%F" "dist\Dorganizer\browser-extension\%%F" >nul
    if errorlevel 1 goto failed
)
echo Windows build is ready in dist\Dorganizer\Dorganizer.exe
exit /b 0

:failed
echo.
echo BUILD FAILED. Read the error above, then press any key to close this window.
pause >nul
exit /b 1

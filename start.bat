@echo off
cd /d "%~dp0"
python --version >nul 2>&1 || (echo Python is not installed. Get it from python.org and tick "Add python.exe to PATH". & pause & exit /b)
python -m pip install mss pillow pynput || (echo Install failed. Check your internet. & pause & exit /b)
python tablet_screen.py
pause

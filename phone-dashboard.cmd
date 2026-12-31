@echo off
cd /d "%~dp0"
if exist "%~dp0.venv\Scripts\activate.bat" call "%~dp0.venv\Scripts\activate.bat"
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0tools\phone_dashboard.ps1"
pause

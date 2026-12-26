@echo off
rem Serves this folder on your computer only.
cd /d "%~dp0"
start "" /b cmd /c "timeout /t 1 >nul & start http://localhost:8766"
python serve.py
if errorlevel 1 pause

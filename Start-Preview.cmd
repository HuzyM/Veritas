@echo off
setlocal
cd /d "%~dp0" || exit /b 1
".venv\Scripts\python.exe" -m backend.preview_stage
if errorlevel 1 pause

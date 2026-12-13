@echo off
cd /d "%~dp0"
start "QuickDock API" cmd /k "call run_backend.bat"
timeout /t 3 /nobreak >nul
start "QuickDock Web UI" cmd /k "call run_frontend.bat"
timeout /t 4 /nobreak >nul
start "" http://localhost:5173

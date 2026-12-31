@echo off
cd /d "%~dp0"
curl.exe -sf --max-time 2 http://127.0.0.1:4179/report >nul 2>&1
if not errorlevel 1 (
 start "" "http://127.0.0.1:4179/"
 exit /b
)
if exist "..\venv\Scripts\python.exe" (
 "..\venv\Scripts\python.exe" -B server.py --open
) else (
 python -B server.py --open
)
if errorlevel 1 pause

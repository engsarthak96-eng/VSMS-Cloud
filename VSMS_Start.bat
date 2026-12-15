@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    echo ERROR: Virtual environment not found.
    pause
    exit /b 1
)
echo Starting VSMS Server...
start "VSMS Server" "%~dp0.venv\Scripts\python.exe" -m flask --app app run --host=0.0.0.0 --port=5000
timeout /t 4 /nobreak >nul
start "" "http://127.0.0.1:5000"
echo.
echo VSMS server is running.
echo Keep the VSMS Server window open.
echo.

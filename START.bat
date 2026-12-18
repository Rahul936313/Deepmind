@echo off
setlocal
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo Creating a local Python environment...
    py -3 -m venv .venv
    if errorlevel 1 (
        echo Python 3.11 or newer is required. Install it from python.org and run this file again.
        exit /b 1
    )
    ".venv\Scripts\python.exe" -m pip install --upgrade pip
    ".venv\Scripts\python.exe" -m pip install -r requirements.txt
    if errorlevel 1 (
        echo Dependency installation failed.
        exit /b 1
    )
    echo.
    echo Install a browser once if Chrome is not available:
    echo   .venv\Scripts\python.exe -m playwright install chromium
    echo.
)

if not exist ".venv\Scripts\pythonw.exe" (
    echo The virtual environment is missing pythonw.exe.
    exit /b 1
)

echo Starting DeepMind Autopilot...
start "" ".venv\Scripts\pythonw.exe" "%~dp0run.py"
endlocal

@echo off
setlocal
cd /d "%~dp0"
if not exist ".autopilot.pid" (
    echo DeepMind Autopilot is not running.
    exit /b 0
)
set /p pid=<".autopilot.pid"
taskkill /PID %pid% /F >nul 2>nul
del ".autopilot.pid" >nul 2>nul
echo DeepMind Autopilot stopped.

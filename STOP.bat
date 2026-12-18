@echo off
setlocal EnableDelayedExpansion
cd /d "%~dp0"

if not exist ".autopilot.pid" (
    echo DeepMind Autopilot is not running.
    exit /b 0
)

set /p PID=<".autopilot.pid"
echo Stopping process !PID!...
taskkill /PID !PID! /T /F >nul 2>&1
del ".autopilot.pid" >nul 2>&1
echo Stopped.
endlocal

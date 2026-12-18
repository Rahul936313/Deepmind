@echo off
setlocal
cd /d "%~dp0"
if exist "dist\DeepMindAutopilot.exe" (
    start "" "dist\DeepMindAutopilot.exe"
) else (
    where py >nul 2>nul
    if %errorlevel%==0 (
        start "" py -3 run.py
    ) else (
        start "" python run.py
    )
)

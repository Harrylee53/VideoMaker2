@echo off
setlocal
cd /d "%~dp0"

if not exist "dist\VideoMaker2\VideoMaker2.exe" (
    echo VideoMaker2 has not been built yet.
    echo Run: .venv\Scripts\python.exe build_executable.py
    pause
    exit /b 1
)

start "VideoMaker2" "dist\VideoMaker2\VideoMaker2.exe" --mode web --open-browser

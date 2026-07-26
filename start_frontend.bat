@echo off
setlocal
cd /d "%~dp0"
echo Starting VideoMaker web app...
if exist ".venv\Scripts\python.exe" (
  ".venv\Scripts\python.exe" launcher.py --mode web
) else (
  py -3 launcher.py --mode web
)
if errorlevel 1 pause

@echo off
setlocal
cd /d "%~dp0"

if exist "dist\VideoMaker2.exe" (
  start "VideoMaker2" "dist\VideoMaker2.exe" --mode web
  exit /b 0
)

if exist ".venv\Scripts\python.exe" (
  ".venv\Scripts\python.exe" launcher.py --mode web
) else (
  py -3 launcher.py --mode web
)

if errorlevel 1 (
  echo.
  echo VideoMaker could not start. Run build.py once, then try again.
  pause
)

@echo off
setlocal
cd /d "%~dp0"

powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\start_latest_release.ps1"
if errorlevel 1 (
    echo.
    echo VideoMaker2 did not start because no approved current release was found.
    echo This guard prevents the old April snapshot from replacing your working edition.
    pause
    exit /b 1
)

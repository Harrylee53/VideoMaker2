@echo off
REM Check if frontend directory exists before attempting to build
if not exist "frontend" (
    echo ERROR: Frontend directory not found!
    exit /b 1
)

cd frontend
if %ERRORLEVEL% NEQ 0 (
    echo ERROR: Failed to change to frontend directory!
    exit /b 1
)

npm run build
set BUILD_ERR=%ERRORLEVEL%
cd ..
if %BUILD_ERR% NEQ 0 (
    echo ERROR: Frontend build failed!
    pause
    exit /b %BUILD_ERR%
)

xcopy /E /I /Y frontend\build\* backend\static\
if %ERRORLEVEL% NEQ 0 (
    echo ERROR: Failed to copy build files!
    pause
    exit /b 1
)

echo Frontend build and deployment completed successfully!
pause

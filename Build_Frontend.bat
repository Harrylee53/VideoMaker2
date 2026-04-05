@echo off
REM Build and deploy the React frontend

REM Check if frontend directory exists
if not exist "frontend" (
    echo ERROR: Frontend directory not found!
    exit /b 1
)

cd frontend
if errorlevel 1 (
    echo ERROR: Failed to change to frontend directory!
    exit /b 1
)

echo Installing frontend dependencies...
call npm install
if errorlevel 1 (
    echo ERROR: Failed to install dependencies!
    exit /b 1
)

echo Building frontend...
call npm run build
if errorlevel 1 (
    echo ERROR: Frontend build failed!
    exit /b 1
)

cd ..
if errorlevel 1 (
    echo ERROR: Failed to change back to root directory!
    exit /b 1
)

echo Copying frontend build to backend static folder...
xcopy /E /I /Y frontend\build\* backend\static\
if errorlevel 1 (
    echo ERROR: Failed to copy build files!
    exit /b 1
)

echo Frontend build and deployment completed successfully!

@echo off
chcp 65001 >nul
title PPT Podcast Video Generator

echo.
echo ========================================
echo   PPT Dual-Speaker Podcast Generator
echo ========================================
echo.

REM Check Python
python --version >nul 2>&1
if errorlevel 1 (
    echo [Error] Python not found. Please install Python 3.9+
    pause
    exit /b 1
)

REM Activate virtual environment
if exist "backend\venv\Scripts\activate.bat" (
    echo Activating virtual environment...
    call backend\venv\Scripts\activate.bat
) else (
    echo [Warning] Virtual environment not found, using system Python
)

REM Kill existing processes on ports 3000 and 8001
echo Cleaning up old processes...
for /f "tokens=5" %%a in ('netstat -ano ^| findstr :3000 ^| findstr LISTENING') do (
    taskkill /PID %%a /F >nul 2>&1
)
for /f "tokens=5" %%a in ('netstat -ano ^| findstr :8001 ^| findstr LISTENING') do (
    taskkill /PID %%a /F >nul 2>&1
)

REM Wait a moment
timeout /t 2 /nobreak >nul

REM Start frontend server in background
echo Starting frontend server on port 3000...
start /B python start_frontend.py

REM Wait for frontend to start
timeout /t 2 /nobreak >nul

REM Start backend server
echo Starting backend server on port 8001...
echo.
echo ========================================
echo   Frontend: http://localhost:3000
echo   Backend:  http://localhost:8001
echo   API Docs: http://localhost:8001/docs
echo ========================================
echo.
echo Press Ctrl+C to stop the server
echo.

python -m uvicorn backend.main:app --host 0.0.0.0 --port 8001

pause

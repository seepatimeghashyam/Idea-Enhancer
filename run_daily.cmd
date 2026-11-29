@echo off
title Idea Enhancer V2 - Daily Run

echo =========================================
echo   Idea Enhancer V2 - DAILY RUN
echo =========================================
echo.

REM Check if virtual environment exists
if not exist "venv" (
    echo [ERROR] Virtual environment not found!
    echo Please run 'run_fresh.cmd' first for initial setup.
    pause
    exit /b 1
)

echo [OK] Virtual environment found
echo.

echo [INFO] Activating virtual environment...
call venv\Scripts\activate.bat

REM Quick check if .env exists
if not exist ".env" (
    echo.
    echo [WARNING] No .env file found!
    echo Copy .env.example to .env and add your API keys.
    echo.
    copy .env.example .env >nul
)

REM Create data directory if needed
if not exist "data" mkdir data

REM Check if node_modules exists
if not exist "node_modules" (
    echo.
    echo [INFO] Installing npm dependencies...
    npm install
    echo.
)

echo.
echo =========================================
echo Starting Idea Enhancer V2...
echo =========================================
echo.
echo Backend API will be at:  http://127.0.0.1:8000
echo Frontend will be at:     http://127.0.0.1:5500
echo API Docs (Swagger):      http://127.0.0.1:8000/docs
echo.
echo Press Ctrl+C in each window to stop the servers
echo =========================================
echo.

REM Start backend API in new window
start "Idea Enhancer API" cmd /k "call venv\Scripts\activate.bat && python -m uvicorn src.main:app --reload --host 127.0.0.1 --port 8000"

REM Give API a moment to start
timeout /t 3 >nul

REM Start frontend with Vite (HMR, stable, fast) in new window
start "Idea Enhancer Frontend" cmd /k "npm run dev"

echo.
echo [SUCCESS] Both servers started!
echo.
echo Open http://127.0.0.1:5500 in your browser
echo.
echo To stop: Close the two command windows that opened
echo.

pause
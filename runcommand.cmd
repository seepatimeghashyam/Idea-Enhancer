@echo off
title Idea Enhancer V2 - Starting...

echo =========================================
echo   Idea Enhancer V2 - Engineering Project Intelligence
echo =========================================
echo.

REM Check if Python is available
where python >nul 2>nul
if %errorlevel% neq 0 (
    echo [ERROR] Python not found in PATH
    echo Please install Python 3.11+ from https://python.org
    pause
    exit /b 1
)

echo [OK] Python found: 
python --version

REM Check if virtual environment exists, create if not
if not exist "venv" (
    echo.
    echo [INFO] Creating virtual environment...
    python -m venv venv
    if %errorlevel% neq 0 (
        echo [ERROR] Failed to create virtual environment
        pause
        exit /b 1
    )
)

echo.
echo [INFO] Activating virtual environment...
call venv\Scripts\activate.bat

REM Upgrade pip
echo.
echo [INFO] Upgrading pip...
python -m pip install --upgrade pip -q

REM Install requirements
echo.
echo [INFO] Installing dependencies...
pip install -r requirements.txt -q

REM Install chromadb with pre-built wheels
echo.
echo [INFO] Installing ChromaDB...
pip install "chromadb>=1.0" --only-binary=chroma-hnswlib -q

echo.
echo [INFO] All dependencies installed!

REM Check for .env file
if not exist ".env" (
    echo.
    echo [WARNING] No .env file found. Creating from example...
    copy .env.example .env >nul
    echo.
    echo =========================================
    echo IMPORTANT: Edit .env file to add your API keys:
    echo   - GEMINI_API_KEY (for AI enhancement)
    echo   - GITHUB_TOKEN (optional, for higher rate limits)
    echo   - SEMANTIC_SCHOLAR_API_KEY (optional)
    echo   - OPENROUTER_API_KEY (optional)
    echo   - HUGGINGFACE_API_KEY (optional)
    echo   - GROQ_API_KEY (optional)
    echo =========================================
    echo.
)

REM Create data directory if needed
if not exist "data" mkdir data

echo.
echo =========================================
echo Starting Idea Enhancer V2...
echo =========================================
echo.
echo Backend API will be at:  http://localhost:8000
echo Frontend will be at:     http://localhost:5500
echo API Docs (Swagger):      http://localhost:8000/docs
echo.
echo Press Ctrl+C to stop both servers
echo =========================================
echo.

REM Start backend API in background
start "Idea Enhancer API" cmd /k "call venv\Scripts\activate.bat && python -m uvicorn src.main:app --reload --host 0.0.0.0 --port 8000"

REM Give API a moment to start
timeout /t 3 >nul

REM Start frontend server
start "Idea Enhancer Frontend" cmd /k "call venv\Scripts\activate.bat && python -m http.server 5500"

echo.
echo [SUCCESS] Both servers started!
echo.
echo Open http://localhost:5500 in your browser
echo.
echo To stop: Close the two command windows that opened
echo.

pause
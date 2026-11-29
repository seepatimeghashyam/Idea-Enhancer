@echo off
title Idea Enhancer V2 - Fresh Setup

echo =========================================
echo   Idea Enhancer V2 - FRESH SETUP
echo =========================================
echo.
echo This will create a virtual environment and install all dependencies.
echo Only run this ONCE for the first time setup.
echo.

REM Check if Python is available
where python >nul 2>nul
if %errorlevel% neq 0 (
    echo [ERROR] Python not found in PATH
    echo Please install Python 3.11+ from https://python.org
    echo Make sure to check "Add Python to PATH" during installation
    pause
    exit /b 1
)

echo [OK] Python found: 
python --version

REM Check if virtual environment already exists
if exist "venv" (
    echo.
    echo [WARNING] Virtual environment already exists!
    echo If you want a completely fresh setup, delete the 'venv' folder first.
    echo.
    set /p choice="Continue anyway? (y/n): "
    if /i not "%choice%"=="y" (
        echo Setup cancelled.
        pause
        exit /b 0
    )
    echo.
    echo [INFO] Removing existing venv...
    rmdir /s /q venv
)

echo.
echo [INFO] Creating virtual environment...
python -m venv venv
if %errorlevel% neq 0 (
    echo [ERROR] Failed to create virtual environment
    pause
    exit /b 1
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
echo [INFO] Installing Python dependencies...
pip install -r requirements.txt -q

REM Install chromadb with pre-built wheels
echo.
echo [INFO] Installing ChromaDB (with pre-built wheels)... 
pip install "chromadb>=1.0" --only-binary=chroma-hnswlib -q

echo.
echo [INFO] All dependencies installed successfully!

REM Install npm dependencies for Vite frontend
echo.
echo [INFO] Installing npm dependencies (Vite)... 
npm install

echo.
echo [INFO] All dependencies installed successfully!

REM Check for .env file
if not exist ".env" (
    echo.
    echo [INFO] No .env file found. Creating from example...
    copy .env.example .env >nul
    echo.
    echo =========================================
    echo IMPORTANT: Edit .env file to add your API keys:
    echo   - GEMINI_API_KEY (for AI enhancement) - REQUIRED
    echo   - GITHUB_TOKEN (optional, for higher rate limits)
    echo   - OPENROUTER_API_KEY (optional)
    echo   - HUGGINGFACE_API_KEY (optional)
    echo   - GROQ_API_KEY (optional)
    echo   - SEMANTIC_SCHOLAR_API_KEY (optional)
    echo   - CORE_API_KEY (optional)
    echo =========================================
    echo.
)

REM Create data directory if needed
if not exist "data" mkdir data

echo.
echo =========================================
echo [SUCCESS] Fresh setup complete!
echo =========================================
echo.
echo Next time, just run: run_daily.cmd
echo.
echo To start the app now, run: run_daily.cmd
echo.
pause
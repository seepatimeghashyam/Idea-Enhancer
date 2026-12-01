@echo off
setlocal
cd /d "%~dp0"

set "PYTHON_EXE="
set "PYTHON_DIR="
if exist "%~dp0.venv\Scripts\python.exe" (
  set "PYTHON_EXE=%~dp0.venv\Scripts\python.exe"
  set "PYTHON_DIR=%~dp0.venv\Scripts"
  goto check_python
)
if exist "%~dp0venv\Scripts\python.exe" (
  set "PYTHON_EXE=%~dp0venv\Scripts\python.exe"
  set "PYTHON_DIR=%~dp0venv\Scripts"
  goto check_python
)

where py >nul 2>nul
if not errorlevel 1 (
  py -3.12 -m venv "%~dp0.venv"
  if errorlevel 1 goto python_setup_error
  set "PYTHON_EXE=%~dp0.venv\Scripts\python.exe"
  set "PYTHON_DIR=%~dp0.venv\Scripts"
  goto check_python
)

where python >nul 2>nul
if errorlevel 1 goto python_missing
python -c "import sys; assert sys.version_info[:2] == (3, 12)" >nul 2>nul
if errorlevel 1 goto python_missing
python -m venv "%~dp0.venv"
if errorlevel 1 goto python_setup_error
set "PYTHON_EXE=%~dp0.venv\Scripts\python.exe"
set "PYTHON_DIR=%~dp0.venv\Scripts"

:check_python
"%PYTHON_EXE%" -c "import sys; assert sys.version_info[:2] == (3, 12)" >nul 2>nul
if errorlevel 1 goto python_missing
"%PYTHON_EXE%" -c "import fastapi, uvicorn, httpx, chromadb, rank_bm25, sentence_transformers, dotenv, pydantic" >nul 2>nul
if errorlevel 1 (
  echo Installing the Python dependencies required by Idea Enhancer...
  "%PYTHON_EXE%" -m pip install -r requirements.txt
  if errorlevel 1 goto dependency_error
)

where npm >nul 2>nul
if errorlevel 1 goto node_missing
node -e "process.exit(Number(process.versions.node.split('.')[0]) < 20 ? 1 : 0)" >nul 2>nul
if errorlevel 1 goto node_missing
if not exist "%~dp0node_modules\vite\bin\vite.js" (
  echo Installing the frontend dependencies required by Idea Enhancer...
  call npm ci
  if errorlevel 1 goto dependency_error
)

if not exist "%~dp0.env" (
  copy "%~dp0.env.example" "%~dp0.env" >nul
  if errorlevel 1 goto env_error
  echo Created .env from .env.example. Add a Gemini key to enable enhancement.
)

echo Starting the API and Vite frontend. Keep the opened server window running.
start "Idea Enhancer API and Frontend" /D "%~dp0" cmd /k "set ""PATH=%PYTHON_DIR%;%PATH%"" && npm run start:dev"
timeout /t 5 /nobreak >nul
start "" "http://127.0.0.1:5500"
exit /b 0

:python_missing
echo Python 3.12 is required. Install it or create a Python 3.12 .venv in this folder.
pause
exit /b 1

:python_setup_error
echo Could not create the Python virtual environment.
pause
exit /b 1

:node_missing
echo Node.js 20 or newer with npm is required. Install it, then run this file again.
pause
exit /b 1

:dependency_error
echo Dependency installation failed. Review the error above and try again.
pause
exit /b 1

:env_error
echo Could not create .env from .env.example.
pause
exit /b 1

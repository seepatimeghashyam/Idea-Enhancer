@echo off
setlocal
cd /d "%~dp0"

if not exist "%~dp0src\main.py" (
  echo This launcher must stay in the Idea Enhancer project folder.
  pause
  exit /b 1
)

set "PYTHON_EXE="
set "PYTHON_ARGS="
if exist "%~dp0.venv\Scripts\python.exe" (
  set "PYTHON_EXE=%~dp0.venv\Scripts\python.exe"
) else (
  where py >nul 2>&1
  if not errorlevel 1 (
    set "PYTHON_EXE=py"
    set "PYTHON_ARGS=-3.12"
  )
)

if not defined PYTHON_EXE (
  echo Python 3.12 was not found. Install Python 3.12 or create a .venv in this folder.
  pause
  exit /b 1
)

"%PYTHON_EXE%" %PYTHON_ARGS% -c "import sys; assert sys.version_info[:2] == (3, 12); import fastapi, uvicorn, httpx, chromadb, rank_bm25, sentence_transformers, dotenv, pydantic" >nul 2>&1
if errorlevel 1 (
  echo Python 3.12 or the project dependencies are missing.
  echo From PowerShell in this folder, run:
  echo   py -3.12 -m venv .venv
  echo   .\.venv\Scripts\Activate.ps1
  echo   python -m pip install -r requirements.txt
  pause
  exit /b 1
)

powershell.exe -NoProfile -Command "try { if ((Invoke-RestMethod 'http://127.0.0.1:8000/health' -TimeoutSec 2).status -eq 'ok') { exit 0 } } catch {}; exit 1" >nul 2>&1
if errorlevel 1 (
  start "Idea Enhancer API" /D "%~dp0" "%PYTHON_EXE%" %PYTHON_ARGS% -m uvicorn src.main:app --host 127.0.0.1 --port 8000
)

powershell.exe -NoProfile -Command "try { $page = Invoke-WebRequest 'http://127.0.0.1:5500/index.html' -UseBasicParsing -TimeoutSec 2; if ($page.StatusCode -eq 200 -and $page.Content.Contains('Idea Enhancer')) { exit 0 } } catch {}; exit 1" >nul 2>&1
if errorlevel 1 (
  start "Idea Enhancer Frontend" /D "%~dp0" "%PYTHON_EXE%" %PYTHON_ARGS% -m http.server 5500 --bind 127.0.0.1
)

powershell.exe -NoProfile -Command "$deadline = (Get-Date).AddSeconds(45); do { $api = $false; $web = $false; try { $api = (Invoke-RestMethod 'http://127.0.0.1:8000/health' -TimeoutSec 2).status -eq 'ok' } catch {}; try { $page = Invoke-WebRequest 'http://127.0.0.1:5500/index.html' -UseBasicParsing -TimeoutSec 2; $web = $page.StatusCode -eq 200 -and $page.Content.Contains('Idea Enhancer') } catch {}; if ($api -and $web) { exit 0 }; Start-Sleep -Seconds 1 } while ((Get-Date) -lt $deadline); exit 1" >nul 2>&1
if errorlevel 1 (
  echo Idea Enhancer did not start. Check whether ports 8000 and 5500 are already in use.
  echo Keep this project folder in place and verify Python 3.12 dependencies are installed.
  pause
  exit /b 1
)

start "" "http://localhost:5500"
echo Idea Enhancer is running. Keep the two server windows open while using it.
exit /b 0

#!/usr/bin/env bash
set -euo pipefail

PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$PROJECT_DIR"

if ! command -v python3.12 >/dev/null 2>&1; then
  echo "Python 3.12 is required. Install it with: brew install python@3.12" >&2
  exit 1
fi
if ! command -v node >/dev/null 2>&1 || ! command -v npm >/dev/null 2>&1; then
  echo "Node.js and npm are required. Install Node.js 20 or newer first." >&2
  exit 1
fi
NODE_MAJOR="$(node -p 'Number(process.versions.node.split(".")[0])')"
if [ "$NODE_MAJOR" -lt 20 ]; then
  echo "Node.js 20 or newer is required. Upgrade Node.js, then double-click this launcher again." >&2
  exit 1
fi

for PORT in 5500 8000; do
  if lsof -nP -iTCP:"$PORT" -sTCP:LISTEN >/dev/null 2>&1; then
    echo "Port $PORT is already in use. Stop the other app/server with Ctrl+C, then try again." >&2
    exit 1
  fi
done

PYTHON="$(command -v python3.12)"
if [ ! -d .venv ]; then
  "$PYTHON" -m venv .venv
fi
VENV_PYTHON="$PROJECT_DIR/.venv/bin/python"

if ! "$VENV_PYTHON" -m pip show fastapi uvicorn httpx rank-bm25 chromadb sentence-transformers python-dotenv pydantic openpyxl xlrd pytest >/dev/null 2>&1; then
  "$VENV_PYTHON" -m pip install --upgrade pip
  "$VENV_PYTHON" -m pip install -r requirements.txt
fi

if [ ! -d node_modules ]; then
  if [ -f package-lock.json ]; then
    npm ci
  else
    npm install
  fi
fi
if [ ! -f .env ]; then
  cp .env.example .env
  echo "Created .env from .env.example. Add a Gemini key there to enable AI enhancement."
fi

echo "Starting Idea Enhancer on this Mac. Your browser will open when the frontend is ready."
echo "Frontend: http://127.0.0.1:5500"
echo "API docs: http://127.0.0.1:8000/docs"
echo "Press Ctrl+C in this window to stop both servers."
export PATH="$PROJECT_DIR/.venv/bin:$PATH"
npm run start:dev

#!/usr/bin/env python3
"""
Quick test to verify the app runs correctly before using runcommand.cmd
"""
import subprocess
import sys
import time
import requests
from pathlib import Path

def test_app():
    print("Testing Idea Enhancer V2...")
    print("=" * 50)
    
    # Test 1: Check Python
    print(f"1. Python: {sys.version.split()[0]}")
    
    # Test 2: Check key imports
    try:
        import fastapi, uvicorn, httpx, chromadb, sentence_transformers
        print("2. Core imports: OK")
    except ImportError as e:
        print(f"2. Core imports: FAILED - {e}")
        return False
    
    # Test 3: Check data files
    data_files = [
        "data/historical_projects_enriched.csv",
        "data/hybrid_local_real.csv",
    ]
    for f in data_files:
        if Path(f).exists():
            print(f"3. Data file {f}: OK")
        else:
            print(f"3. Data file {f}: MISSING")
            return False
    
    # Test 4: Check source files
    src_files = [
        "src/main.py",
        "src/hybrid_search.py",
        "src/multi_model.py",
        "src/additional_providers.py",
    ]
    for f in src_files:
        if Path(f).exists():
            print(f"4. Source {f}: OK")
        else:
            print(f"4. Source {f}: MISSING")
            return False
    
    # Test 5: Check frontend files
    frontend_files = [
        "index.html", "search.html", "results.html", 
        "about.html", "get-started.html", "history.html", "settings.html",
        "search.js", "results.js", "history.js", "settings.js", "get-started.js",
        "shared/auth.js", "shared/router.js",
        "styles.css"
    ]
    for f in frontend_files:
        if Path(f).exists():
            print(f"5. Frontend {f}: OK")
        else:
            print(f"5. Frontend {f}: MISSING")
            return False
    
    print("=" * 50)
    print("All checks passed! Ready to run.")
    print("Execute: runcommand.cmd")
    return True

if __name__ == "__main__":
    success = test_app()
    sys.exit(0 if success else 1)
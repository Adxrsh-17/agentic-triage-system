@echo off
setlocal enabledelayedexpansion

echo ====================================================================
echo   TriageFlow Clinical Decision Support Platform - Local Dev Runner
echo ====================================================================
echo.

:: 1. Check Python
python --version >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Python is not installed or not in PATH. Please install Python 3.11+.
    pause
    exit /b 1
)

:: 2. Check Node.js
node --version >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Node.js is not installed or not in PATH. Please install Node.js 18+.
    pause
    exit /b 1
)

:: 3. Check / Create .env
if not exist ".env" (
    echo [INFO] No .env found. Copying from .env.example...
    copy .env.example .env >nul
)

:: 4. Set Python path
set PYTHONPATH=.;packages/triage_core;apps/api

echo [1/2] Starting FastAPI Backend on http://localhost:8000 ...
start "TriageFlow Backend (FastAPI)" cmd /k "set PYTHONPATH=.;packages/triage_core;apps/api && python -m uvicorn apps.api.src.main:app --host 127.0.0.1 --port 8000 --reload"

echo [2/2] Starting Next.js Web Frontend on http://localhost:3000 ...
start "TriageFlow Frontend (Next.js)" cmd /k "cd apps\web && npm run dev"

echo.
echo ====================================================================
echo   TriageFlow is now running!
echo   - Web UI:      http://localhost:3000
echo   - API Docs:    http://localhost:8000/docs
echo   - Healthcheck: http://localhost:8000/health
echo ====================================================================
echo   To stop all servers, close the opened command windows.
echo.
pause

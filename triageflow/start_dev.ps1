<#
.SYNOPSIS
    TriageFlow 1-Command Local Development Startup Script (PowerShell).
.DESCRIPTION
    Checks Python and Node.js environments, seeds default configuration if missing,
    and launches FastAPI and Next.js frontend concurrently.
#>

Write-Host "====================================================================" -ForegroundColor Cyan
Write-Host "  TriageFlow Clinical Decision Support Platform - Local Dev Runner" -ForegroundColor Cyan
Write-Host "====================================================================" -ForegroundColor Cyan
Write-Host ""

# 1. Check Python
try {
    $pyVer = python --version 2>&1
    Write-Host "[OK] Detected: $pyVer" -ForegroundColor Green
} catch {
    Write-Host "[ERROR] Python is not installed or not in PATH." -ForegroundColor Red
    exit 1
}

# 2. Check Node.js
try {
    $nodeVer = node --version 2>&1
    Write-Host "[OK] Detected: Node.js $nodeVer" -ForegroundColor Green
} catch {
    Write-Host "[ERROR] Node.js is not installed or not in PATH." -ForegroundColor Red
    exit 1
}

# 3. Check / Initialize .env
if (-not (Test-Path ".env")) {
    Write-Host "[INFO] Initializing .env from .env.example..." -ForegroundColor Yellow
    Copy-Item ".env.example" ".env"
}

# 4. Set PYTHONPATH
$env:PYTHONPATH = ".;packages/triage_core;apps/api"

# 5. Launch Backend
Write-Host "[1/2] Launching FastAPI Backend on http://localhost:8000 ..." -ForegroundColor Cyan
Start-Process powershell -ArgumentList "-NoExit", "-Command", "`$env:PYTHONPATH='.;packages/triage_core;apps/api'; python -m uvicorn apps.api.src.main:app --host 127.0.0.1 --port 8000 --reload"

# 6. Launch Frontend
Write-Host "[2/2] Launching Next.js App on http://localhost:3000 ..." -ForegroundColor Cyan
Start-Process powershell -ArgumentList "-NoExit", "-Command", "Set-Location 'apps/web'; npm run dev"

Write-Host ""
Write-Host "====================================================================" -ForegroundColor Green
Write-Host "  TriageFlow is now launching!" -ForegroundColor Green
Write-Host "  - Web UI:      http://localhost:3000" -ForegroundColor White
Write-Host "  - API Swagger: http://localhost:8000/docs" -ForegroundColor White
Write-Host "  - Healthcheck: http://localhost:8000/health" -ForegroundColor White
Write-Host "====================================================================" -ForegroundColor Green
Write-Host "  To terminate, simply close the opened PowerShell terminal windows."
Write-Host ""

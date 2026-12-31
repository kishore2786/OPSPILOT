# OPSPILOT One-Click Development Launcher (Windows PowerShell)
$ErrorActionPreference = "Stop"

$Root = "C:\OPSPILOT"
$BackendPy = Join-Path $Root "backend\.venv\Scripts\python.exe"
$Alembic = Join-Path $Root "backend\.venv\Scripts\alembic.exe"

Write-Host "=== Starting OPSPILOT ===" -ForegroundColor Cyan

# Ensure DB migrations & seed
Push-Location (Join-Path $Root "backend")
& $Alembic upgrade head
& $BackendPy (Join-Path $Root "database\seed.py")
Pop-Location

# Start FastAPI Backend
Write-Host "Launching FastAPI backend on http://127.0.0.1:8000 ..." -ForegroundColor Green
Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$Root\backend'; .\.venv\Scripts\uvicorn.exe app.main:app --host 127.0.0.1 --port 8000 --reload"

# Start Vite Frontend
Write-Host "Launching OPSPILOT Desktop UI on http://localhost:5173 ..." -ForegroundColor Green
Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$Root\desktop'; npm run dev"

Write-Host ""
Write-Host "OPSPILOT is starting!" -ForegroundColor Cyan
Write-Host "  UI:       http://localhost:5173"
Write-Host "  API Docs: http://127.0.0.1:8000/api/docs"
Write-Host "  Demo:     admin@opspilot.io / OpsPilot@2026! (DEV ONLY)"

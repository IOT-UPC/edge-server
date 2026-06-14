# setup_edge.ps1 — PsyMed Edge Server (Flask) quick-start for Windows
# Run from the edge_server directory:
#   cd edge_server
#   .\setup_edge.ps1

Write-Host "=== PsyMed Edge Server Setup (Flask) ===" -ForegroundColor Cyan

if (-not (Test-Path "venv")) {
    Write-Host "Creating virtual environment..." -ForegroundColor Yellow
    python -m venv venv
}

& "venv\Scripts\Activate.ps1"

Write-Host "Installing dependencies..." -ForegroundColor Yellow
pip install -r requirements.txt

if (-not (Test-Path ".env")) {
    Copy-Item ".env.example" ".env"
    Write-Host ".env created from .env.example" -ForegroundColor Green
}

Write-Host "Initializing database..." -ForegroundColor Yellow
python -c "from app import create_app; create_app()"
python cli.py seed_demo_device

Write-Host ""
Write-Host "=== Setup complete! ===" -ForegroundColor Green
Write-Host "Start server:  python run.py" -ForegroundColor Cyan
Write-Host "Health check:  http://localhost:8000/api/health" -ForegroundColor Cyan
Write-Host "Test reading:  .\test_reading.ps1" -ForegroundColor Cyan

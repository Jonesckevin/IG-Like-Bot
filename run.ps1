# Instagram Bot Launcher - PowerShell Script
Write-Host "========================================" -ForegroundColor Cyan
Write-Host "Instagram Auto Like & Comment Bot" -ForegroundColor Cyan
Write-Host "Qt Edition" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""

# Check if virtual environment exists
if (Test-Path "venv\Scripts\Activate.ps1") {
    Write-Host "✓ Activating virtual environment..." -ForegroundColor Green
    & "venv\Scripts\Activate.ps1"
}
elseif (Test-Path ".venv\Scripts\Activate.ps1") {
    Write-Host "✓ Activating virtual environment..." -ForegroundColor Green
    & ".venv\Scripts\Activate.ps1"
}
else {
    Write-Host "⚠ Virtual environment not found!" -ForegroundColor Yellow
    Write-Host "Creating virtual environment..." -ForegroundColor Yellow
    python -m venv .venv
    & ".venv\Scripts\Activate.ps1"
    Write-Host "Installing dependencies..." -ForegroundColor Yellow
    pip install -r requirements.txt
}

Write-Host "✓ Starting Qt GUI application..." -ForegroundColor Green
Write-Host ""

# Run the application
python -B app/main.py

Write-Host ""
Write-Host "Application closed." -ForegroundColor Cyan

deactivate
Write-Host "✓ Virtual environment deactivated." -ForegroundColor Green
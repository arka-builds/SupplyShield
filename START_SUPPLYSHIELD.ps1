# Run from the SupplyShield project root in PowerShell.
$ErrorActionPreference = "Stop"
if (!(Test-Path ".env")) {
    Write-Host "Missing .env. Copy .env.example to .env and enter your local MySQL credentials." -ForegroundColor Yellow
    exit 1
}
if (!(Test-Path "frontend\node_modules")) {
    Write-Host "Installing frontend dependencies..."
    Push-Location frontend
    npm install
    Pop-Location
}
Write-Host "Starting SupplyShield API at http://127.0.0.1:8000"
Start-Process powershell -ArgumentList "-NoExit", "-Command", "python -m uvicorn api.main:app --reload --host 127.0.0.1 --port 8000" -WorkingDirectory (Get-Location).Path
Write-Host "Starting React frontend at http://localhost:5173"
Push-Location frontend
npm run dev
Pop-Location


# SupplyShield launcher - always use this script's own directory

$ErrorActionPreference = "Stop"

$ProjectRoot = $PSScriptRoot
$ApiEntry = Join-Path $ProjectRoot "api\main.py"
$FrontendDir = Join-Path $ProjectRoot "frontend"

if (!(Test-Path $ApiEntry)) {
    throw "SupplyShield API not found. Check the project folder."
}

if (!(Test-Path (Join-Path $FrontendDir "package.json"))) {
    throw "SupplyShield frontend not found."
}

Set-Location $ProjectRoot

if (!(Test-Path ".env")) {
    Write-Host "Missing .env. Copy .env.example to .env first." -ForegroundColor Yellow
    exit 1
}

if (!(Test-Path (Join-Path $FrontendDir "node_modules"))) {
    Write-Host "Installing frontend dependencies..."
    Push-Location $FrontendDir
    npm install
    Pop-Location
}

Write-Host "Starting SupplyShield API..."
Start-Process powershell.exe `
    -WorkingDirectory $ProjectRoot `
    -ArgumentList @(
        "-NoExit",
        "-Command",
        "python -m uvicorn api.main:app --reload --host 127.0.0.1 --port 8000"
    )

Write-Host "Starting SupplyShield frontend..."
Set-Location $FrontendDir
npm run dev

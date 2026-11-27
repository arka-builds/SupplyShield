
@echo off
setlocal

REM Always launch from this script's directory
cd /d "%~dp0"

if not exist "api\main.py" (
    echo SupplyShield API not found.
    pause
    exit /b 1
)

if not exist "frontend\package.json" (
    echo SupplyShield frontend not found.
    pause
    exit /b 1
)

if not exist ".env" (
    echo Missing .env. Copy .env.example to .env first.
    pause
    exit /b 1
)

if not exist "frontend\node_modules" (
    cd frontend
    call npm install
    cd ..
)

start "SupplyShield API" /D "%CD%" cmd /k python -m uvicorn api.main:app --reload --host 127.0.0.1 --port 8000

cd frontend
call npm run dev

pause

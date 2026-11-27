@echo off
setlocal
if not exist .env (
  echo Missing .env. Copy .env.example to .env and configure MySQL.
  pause
  exit /b 1
)
start "SupplyShield API" cmd /k python -m uvicorn api.main:app --reload --host 127.0.0.1 --port 8000
cd frontend
if not exist node_modules call npm install
npm run dev

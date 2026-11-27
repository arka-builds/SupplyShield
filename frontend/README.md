# SupplyShield Frontend

React + Vite + JavaScript + Recharts + Lucide.

## Requirements
- Node.js 20 LTS or later
- npm

## Run
From this folder:

```powershell
npm install
npm run dev
```

Open http://localhost:5173.

The API must be running at http://127.0.0.1:8000. Set `VITE_API_BASE_URL` in a `.env` file here if the API uses a different address.

## Features
CRUD forms (suppliers, products, inventory, purchase orders), search/filter/CSV export on every list page,
and an API-key prompt when the backend has `SUPPLYSHIELD_API_KEY` set. Build for production with
`npm run build` (set `VITE_API_BASE_URL` first); see `../DEPLOYMENT.md`.

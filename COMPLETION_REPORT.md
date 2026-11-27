# SupplyShield — Completion and Verification Notes

## 1. CRUD (the first priority)
- **Backend** (`api/crud.py`, `api/deps.py`): create / update / delete for suppliers, products, purchase orders and
  inventory; list endpoint for products; `/api/lookups` for form dropdowns. Parameterised SQL in transactions,
  input validation (quantity, costs, dates, Delivered-needs-actual-date), auto-generated IDs, and friendly
  409/404/422 errors (e.g. deleting a supplier that still has orders is refused with an explanation).
- **Frontend** (`frontend/src/crud.jsx`, `App.jsx`): add/edit/delete modals with client-side validation, confirm-delete
  dialogs, toasts, a new **Products** page, row actions on Suppliers / Inventory / Purchase orders, API-key prompt.
- **Safety**: optional `SUPPLYSHIELD_API_KEY` protects all writes; CORS now allows POST/PUT/DELETE and is configurable.

## 2. Roadmap status
| Phase | Result |
|---|---|
| 1. Database verification | Done. Schema loads; `test_connection`, `mysql_diagnostics` and all 9 DB-backed analytics scripts run clean; web API, CSV exports and raw SQL reconcile exactly (10 orders, 7 completed, 3 late, 57.14% on-time, ₹280,660 stock value). |
| 2. Application testing | Done. All 8 pages exercised in a real browser (Playwright): full CRUD cycles, validation, FK-protection, search (incl. regex characters), filters, CSV export, API-key flow, mobile form layout. 20 pytest tests pass. |
| 3. Power BI finalisation | Partly done. PBIX layout audited and documented in `powerbi/POWERBI_REFRESH_CHECKLIST.md` (table-name mismatch with `measures.dax`, a fifth synthetic-predictions table, measures hosted on `inventory`). **Refreshing the model, checking slicer interactions and saving the PBIX needs Power BI Desktop.** |
| 4. ML improvement | Done within what synthetic data allows. New `validate_delivery_model.py` (time-aware split and CV, baselines, permutation importance, calibration, leakage review, readiness gate); generator aligned with the database reference data; pipeline and ML page updated. |
| 5. Deployment | Prepared. `Dockerfile`, `frontend/Dockerfile` + nginx, `docker-compose.yml`, DB TLS option, CORS/API-key env vars, `DEPLOYMENT.md`. Compose file validated; images not built here (no Docker daemon). |

## 3. Bugs fixed along the way
- Search used regex matching: typing `(` returned a server error. Now literal.
- Overview "Risk distribution" counted only the top 8 risks and its chart colours could disagree with the legend. Now counts the full register with fixed per-priority colours.
- Risk-register search box did nothing. Now filters.
- Stale data from the previous page flashed on navigation, and out-of-order responses could show old results. Fixed.
- Dates could display a day early in some time zones. Fixed.
- CSV export neutralises spreadsheet formulas and opens correctly in Excel (BOM).
- Empty tables no longer crash the overview/risk endpoints.
- Synthetic generator disagreed with the database about supplier categories and product costs. Aligned.

## 4. Honest limitations
- **The ML model is not ready for decisions.** On time-aware validation it does not beat a per-supplier late-rate baseline (hold-out AUC 0.685 vs 0.666), and the labels are simulated. The ML page says so.
- The seeded MySQL data is 10 synthetic orders; most suppliers are `LIMITED DATA`. Real, permissioned history is needed.
- Writes are protected only by a shared API key. For a public deployment add HTTPS and per-user login (see `DEPLOYMENT.md`).
- Not verified: Power BI Desktop steps, Docker image builds, MySQL 8 specifically (tests ran on MariaDB 10.11; the SQL is standard).

# SupplyShield — Supply Chain Analytics & Risk Intelligence

SupplyShield is a portfolio prototype for supplier performance, inventory health,
and delivery-risk analysis. It combines **MySQL, Python, Power BI, and an
experimental scikit-learn workflow**.

> **Data and model limitation:** The included database starter rows and ML training
> dataset are synthetic demonstrations. The ML probabilities and evaluation scores
> are not validated forecasts and must not be used for purchasing or operational
> decisions.

## Project capabilities

- Supplier delivery performance: completed orders, on-time rate, late orders,
  and average delay.
- Inventory health: stock coverage, reorder-point gaps, and risk prioritization.
- Rule-based supplier and inventory risk scoring.
- Actionable recommendations and a consolidated risk register.
- Data-quality checks for relational data.
- Experimental delivery-delay classification, evaluation, and batch prediction.
- Power BI report with KPI cards, charts, and slicers.

## Technology stack

| Technology | Role |
|---|---|
| Python, pandas, NumPy | Analytics, data preparation, risk logic |
| MySQL 8 | Relational storage |
| SQLAlchemy, mysql-connector-python | Python database access |
| scikit-learn, joblib | Experimental model pipeline |
| Power BI Desktop | Interactive business reporting |
| Git / GitHub | Version control and project sharing |

## Repository structure

```text
SupplyShield/
├── database_setup.sql                 # Non-destructive MySQL schema + demo rows
├── db_connection.py                   # Shared validated MySQL connection
├── mysql_diagnostics.py               # Read-only DB and integrity checks
├── SupplyShield_Dashboard.pbix        # Existing Power BI report
├── SupplyShield_PowerBI_Theme.json    # Navy/teal theme to import in Power BI
├── powerbi/
│   ├── measures.dax                   # Suggested business measures
│   └── DASHBOARD_DESIGN_GUIDE.md      # Layout and formatting guidance
├── supplier_analytics.py
├── inventory_analytics.py
├── risk_report.py
├── supplier_risk_scoring.py
├── inventory_risk_prioritization.py
├── unified_risk_register.py
├── risk_recommendations.py
├── data_quality.py
├── generate_synthetic_data.py
├── validate_synthetic_data.py
├── train_delivery_model.py
├── evaluate_model.py
├── improve_delivery_model.py
├── save_final_model.py
├── batch_delivery_predictions.py
├── validate_batch_predictions.py
├── test_delivery_model.py
├── integration_check.py
├── run_supplyshield_checks.py
├── requirements.txt
├── requirements-lock.txt
└── README.md
```

## Quick start: offline demo and model workflow

Python 3.10+ is recommended. From the project root:

```bash
python -m venv .venv
```

Windows PowerShell:
```powershell
.venv\Scripts\Activate.ps1
```

macOS/Linux:
```bash
source .venv/bin/activate
```

Install dependencies:
```bash
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

Run the reproducible offline demo pipeline:
```bash
python run_supplyshield_checks.py
```

The runner generates synthetic data, validates it, trains and evaluates the baseline
model, compares alternatives, saves the final model, generates batch predictions,
and checks the prediction interface. It does not require MySQL.

Individual commands:
```bash
python generate_synthetic_data.py
python validate_synthetic_data.py
python train_delivery_model.py
python evaluate_model.py
python improve_delivery_model.py
python save_final_model.py
python batch_delivery_predictions.py
python validate_batch_predictions.py
python test_delivery_model.py
```

## MySQL setup and verification

The MySQL integration uses one shared connection module (`db_connection.py`) so
all database-backed scripts read the same `.env` settings. The setup SQL is
non-destructive: it creates missing tables and inserts demo rows only when their
primary keys do not already exist. It does **not** drop tables.

### 1. Start MySQL Server

Install MySQL Server 8 and make sure its Windows service is running. You can use
MySQL Workbench to execute the setup script.

### 2. Create the database and tables

In MySQL Workbench, open `database_setup.sql` and execute it. It creates:

- `suppliers`
- `products`
- `purchase_orders`
- `inventory`

The included starter records are synthetic demonstration data. Existing rows
with the same primary keys are left unchanged because the seed uses `INSERT IGNORE`.

### 3. Configure credentials on Windows

From the project folder in PowerShell:

```powershell
Copy-Item .env.example .env
notepad .env
```

Set the values to match your local MySQL account. For example:

```text
DB_HOST=127.0.0.1
DB_PORT=3306
DB_USER=root
DB_PASSWORD=your_actual_mysql_password
DB_NAME=supplyshield
```

Do not include quotation marks unless they are part of your password. Never
commit `.env` or share screenshots containing your password. `.gitignore` excludes it.

### 4. Install dependencies and verify the connection

```powershell
python -m pip install -r requirements.txt
python test_connection.py
python mysql_diagnostics.py
```

`test_connection.py` verifies the server connection, selected database, and all
four core tables, then prints their row counts. `mysql_diagnostics.py` performs
read-only checks for missing relationships and inconsistent delivered-order data.

### 5. Run database-backed analytics

```powershell
python supplier_analytics.py
python inventory_analytics.py
python risk_report.py
python supplier_risk_scoring.py
python inventory_risk_prioritization.py
python unified_risk_register.py
python risk_recommendations.py
python data_quality.py
```

These scripts read from MySQL and export CSV reports into the project folder.
They do not write analytics results back into the source tables. The shared
`db_connection.py` module validates the required credentials and uses SQLAlchemy
connection health checks. If MySQL is not configured, offline model checks can
still run, but database-backed analytics cannot.

### Troubleshooting

- **Can't connect / connection refused:** Start the MySQL80 service (or the
  service name used by your installation) and confirm the port is `3306`.
- **Access denied:** Recheck `DB_USER` and `DB_PASSWORD`; the password is the
  MySQL account password, not your Windows password.
- **Unknown database:** Execute `database_setup.sql` in MySQL Workbench.
- **Table doesn't exist:** Confirm Workbench executed the whole setup script and
  that `DB_NAME=supplyshield` matches the database you created.
- **Module not found:** Activate the project's virtual environment and run
  `python -m pip install -r requirements.txt` again.

Never paste your database password into chat or commit it to GitHub.

## One-command database analytics (Power BI-ready exports)

After MySQL is connected and the four core tables have been verified, run:

```powershell
python run_mysql_analytics.py
```

The runner reads `suppliers`, `products`, `purchase_orders`, and `inventory` from
MySQL and writes five CSV files into the `outputs/` folder:

| Export | Contents |
|---|---|
| `supplier_delivery_analysis.csv` | Supplier order counts, completed deliveries, late orders, on-time rate, average delay |
| `inventory_risk_analysis.csv` | Stock, reorder gap, stock-cover days, inventory value, inventory status |
| `purchase_order_delivery_analysis.csv` | Order-level delivery variance and on-time/late/not-delivered status |
| `unified_risk_register.csv` | Rule-based supplier and inventory priorities with recommended actions |
| `supplyshield_executive_summary.csv` | KPI names and values for executive cards |

The runner does not modify the MySQL source tables. It overwrites only its own
generated CSV exports in `outputs/`. The outputs are excluded from Git by
`.gitignore`, so review them before sharing or committing.

The supplier risk register labels suppliers with fewer than three completed
deliveries as `LIMITED DATA`. This is intentional because the current sample
contains few orders per supplier. Risk scores are rule-based prioritization,
not validated predictions.

## Power BI dashboard

Open `SupplyShield_Dashboard.pbix` in Power BI Desktop. The uploaded report was
inspected and contains 15 visuals: 6 cards, 5 clustered bar charts, 1 line chart,
and 3 slicers.

For a consistent executive style:
1. In Power BI Desktop, select **View → Themes → Browse for themes**.
2. Import `SupplyShield_PowerBI_Theme.json`.
3. Review `powerbi/DASHBOARD_DESIGN_GUIDE.md` for a suggested 16:9 layout.
4. Use `powerbi/measures.dax` as a starting point for business KPIs. Adjust table
   names if your PBIX model uses different names.
5. Check that slicers filter all intended visuals and that inventory and supplier
   measures reconcile to the source tables.

**Note:** The PBIX is preserved from the uploaded archive. Its graphical layout has
not been automatically rearranged in this update; apply the theme/layout in Power BI
Desktop and save the resulting PBIX there.

## Model evaluation and limitations

The ML workflow uses synthetic data and a held-out test split. In the current run,
the baseline Random Forest scored 0.59 accuracy and 0.577 ROC-AUC on the synthetic
test split. The alternative regularized Random Forest scored 0.60 test accuracy and
0.623 late-class F1. These numbers only describe this generated demonstration data.
A training/test accuracy gap was also observed, so overfitting is a concern.

Before any real operational use, obtain a sufficiently large, representative,
permissioned historical dataset; review feature leakage; use time-aware validation;
compare to meaningful baselines; assess calibration and drift; and obtain domain
review. The project deliberately labels generated records and predictions as synthetic.

## Security and data handling

- Do not commit `.env`, database passwords, or private operational data.
- Use synthetic/sample data in public GitHub repositories unless you have permission
  to publish real records.
- Review generated CSVs and model artifacts before committing them.

## Portfolio summary

Built a supply-chain analytics prototype integrating MySQL, Python-based supplier
and inventory analysis, rule-based risk prioritization, Power BI reporting, data
quality checks, and an experimental synthetic-data delivery-delay model.


## Full-stack web application (React + FastAPI)

SupplyShield now includes a local web application with a React frontend and a
read-only FastAPI backend. It reuses the existing MySQL database and analytics
logic. The existing Power BI `.pbix` is preserved and is not modified by the web app.

### Requirements
- Python 3.10+
- Node.js 20 LTS or later
- MySQL Server running locally
- A configured project-root `.env` file

### Install backend dependencies
```powershell
python -m pip install -r requirements.txt
```

### Start the API
From the project root:
```powershell
python -m uvicorn api.main:app --reload --host 127.0.0.1 --port 8000
```
API documentation: http://127.0.0.1:8000/docs

### Start the frontend
Open a second terminal:
```powershell
cd frontend
npm install
npm run dev
```
Open http://localhost:5173.

### Windows convenience launcher
Run `START_SUPPLYSHIELD.ps1` from PowerShell, or double-click `START_SUPPLYSHIELD.bat`.
The launcher expects Node.js/npm and Python to be installed.

### Web application pages
- Overview: database-backed KPIs, supplier and inventory charts, recent orders and priority risks.
- Suppliers: delivery performance and delay history.
- Inventory: stock cover, reorder gaps and inventory valuation.
- Purchase orders: order-level delivery variance and outcomes.
- Risk register: rule-based supplier and inventory risk prioritisation.
- Data quality: read-only validation checks.
- ML prototype: displays saved model metadata and its synthetic-data limitations.

### Security and scope notes
- API endpoints are GET-only and the app does not create, update, or delete source MySQL records.
- Keep `.env` private; never commit database credentials.
- CORS is configured for the local Vite development origin.
- The included ML model was trained on synthetic labels. The UI explicitly identifies it as a prototype; no operational prediction claim is made.
- This is a local development setup, not a public production deployment. Before internet-facing deployment, add production authentication, HTTPS, secrets management, rate limiting, logging, backups and a managed database.

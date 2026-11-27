# Power BI: use the database-driven analytics exports

## Generate the exports

From the project root, with MySQL running and `.env` configured:

```powershell
python run_mysql_analytics.py
```

The command creates these files under `outputs/`:

- `supplyshield_executive_summary.csv`
- `supplier_delivery_analysis.csv`
- `inventory_risk_analysis.csv`
- `purchase_order_delivery_analysis.csv`
- `unified_risk_register.csv`

## Load the exports in Power BI Desktop

1. Open Power BI Desktop.
2. Select **Home → Get data → Text/CSV**.
3. Select each CSV in the project's `outputs` folder and choose **Load**.
4. Rename the imported tables if desired, but keep names consistent with the fields
   used in your visuals.
5. Build KPI cards from `supplyshield_executive_summary` using `metric` and `value`.
6. Use `supplier_delivery_analysis` for supplier on-time/late charts.
7. Use `inventory_risk_analysis` for stock-versus-reorder and stock-cover visuals.
8. Use `purchase_order_delivery_analysis` for order-level delivery trends.
9. Use `unified_risk_register` for a prioritised action/risk table.

## Refreshing

After running `python run_mysql_analytics.py` again, return to Power BI Desktop and
select **Home → Refresh**. If the CSV file paths have not changed, Power BI reloads
the updated exports.

## Important distinction

This CSV export route is a straightforward bridge from MySQL/Python into the
existing PBIX. It does not automatically rewrite the existing PBIX model or
rearrange its visuals. You may need to add these CSV tables and update visual field
bindings in Power BI Desktop. A direct MySQL connector is also possible, but it
requires configuring the MySQL connector/driver on the Power BI computer.

The included sample database has only a small number of records. Treat trends and
supplier rankings as illustrative until there is more representative operational
history.

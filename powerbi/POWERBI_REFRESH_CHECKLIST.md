# Power BI finalisation checklist

Power BI Desktop is required for the steps below; they could not be performed in the
authoring environment. What *was* verified is listed first.

## Audit of `SupplyShield_Dashboard.pbix` (report layout)
- Page 1 holds 15 visuals: 6 cards, 5 clustered bar charts, 1 line chart, 3 slicers.
- Tables in the model are named `supplyshield suppliers`, `supplyshield products`,
  `supplyshield purchase_orders`, `supplyshield inventory` (MySQL import naming).
  `powerbi/measures.dax` uses short names (`suppliers[...]`); when pasting a measure into the PBIX,
  replace e.g. `purchase_orders[` with `'supplyshield purchase_orders'[`.
- The existing measures (Completed Orders, Late Orders, On-Time Delivery %, Low-Cover Products,
  Supplier Late %) are hosted on the `inventory` table. This works but is unintuitive: consider a
  dedicated empty `_Measures` table.
- One bar chart uses a **fifth table**, `supplyshield_batch_predictions (2)` (a CSV of
  *synthetic* demo predictions). It is not part of the four-table MySQL model, it points at a local
  CSV path that will break on other machines, and its values are not validated forecasts.

## Steps in Power BI Desktop
1. Home -> Transform data -> Data source settings: confirm the MySQL server/database, then **Refresh**.
   Confirm the four tables load without errors and row counts match `python test_connection.py`.
2. Model view: confirm relationships
   - `suppliers[supplier_id]` 1 -> * `purchase_orders[supplier_id]`
   - `products[product_id]` 1 -> * `purchase_orders[product_id]`
   - `products[product_id]` 1 -> 1 `inventory[product_id]`
   Single-direction filtering from dimensions to facts.
3. Reconcile with the web app / `outputs/supplyshield_executive_summary.csv`. With the seed data:
   10 orders, 7 completed, 3 late, 57.14% on-time, 4 suppliers, 4 products, inventory value 280,660.
4. Slicers (supplier_region, supplier_name, category): Format -> Edit interactions and confirm each
   one filters all intended visuals. Test that region filters the supplier charts.
5. Either remove the predictions chart or retitle it "Illustrative (synthetic) predictions" and
   repoint it to a stable data source.
6. View -> Themes -> import `SupplyShield_PowerBI_Theme.json`, then arrange per `DASHBOARD_DESIGN_GUIDE.md`.
7. Because the web app can now edit data, remember Power BI only shows new rows after a **Refresh**
   (or scheduled refresh in the Power BI service).
8. Save the PBIX; commit it only if it contains no real or sensitive data.

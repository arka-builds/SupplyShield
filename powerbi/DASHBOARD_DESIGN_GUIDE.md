# Power BI Dashboard Design Guide

## Apply the theme
Power BI Desktop: View → Themes → Browse for themes → select
`SupplyShield_PowerBI_Theme.json`. The palette uses navy, teal, blue, amber and red.

## Recommended executive overview (16:9)
1. Header: SupplyShield | Supply Chain Analytics & Risk Intelligence.
2. KPI strip: Total Purchase Orders, Completed Deliveries, On-Time Delivery %,
   Late Orders, Total Suppliers, Products At/Below Reorder.
3. Main row: Supplier On-Time Delivery % (horizontal bar, worst first);
   Inventory Stock vs Reorder Point (clustered bar); Purchase Orders by Month (line).
4. Bottom row: supplier delivery status and inventory risk/stock-cover table.
5. Compact slicer rail: Supplier, Product Category, Region, Order Date.

## Design rules
- Use 1280×720 or 1440×810 canvas, 20 px margins and consistent gutters.
- Equal-size KPI cards; short labels and consistent number formats.
- Percentages: one decimal; counts: whole numbers; currency: correct unit.
- Teal = positive/on-time; amber = caution; red = critical; blue = neutral.
- Sort supplier risk charts worst-to-best. Avoid 3-D visuals and unnecessary borders.
- Ensure slicers filter all relevant visuals.

## Model relationships
- suppliers[supplier_id] 1:* purchase_orders[supplier_id]
- products[product_id] 1:* purchase_orders[product_id]
- products[product_id] 1:1 inventory[product_id] for one inventory row per product.
- Prefer single-direction filtering from dimensions to facts. Add a Date table for
  multi-year trend analysis.

## Existing PBIX audit
The uploaded PBIX contains 15 visuals: 6 cards, 5 clustered bar charts, 1 line chart,
and 3 slicers. This guide and theme prepare a redesign. The PBIX has not been
graphically rearranged by an automated desktop editor; apply the theme and layout
in Power BI Desktop, then save the PBIX.

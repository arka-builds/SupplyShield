"""Run all database-backed SupplyShield analytics and export Power BI-ready CSVs.

Usage:
    python run_mysql_analytics.py

All exports are written to ./outputs. The source MySQL tables are read-only.
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd
from sqlalchemy import text

from db_connection import create_db_engine
from unified_risk_register import build_inventory_risks, build_supplier_risks

PROJECT_DIR = Path(__file__).resolve().parent
OUTPUT_DIR = PROJECT_DIR / "outputs"

SUPPLIER_QUERY = """
SELECT
    s.supplier_id,
    s.supplier_name,
    COUNT(po.order_id) AS total_orders,
    SUM(CASE WHEN po.actual_delivery_date IS NOT NULL THEN 1 ELSE 0 END) AS completed_orders,
    SUM(
        CASE WHEN po.actual_delivery_date IS NOT NULL
                   AND po.expected_delivery_date IS NOT NULL
                   AND po.actual_delivery_date <= po.expected_delivery_date
             THEN 1 ELSE 0 END
    ) AS on_time_orders,
    SUM(
        CASE WHEN po.actual_delivery_date IS NOT NULL
                   AND po.expected_delivery_date IS NOT NULL
                   AND po.actual_delivery_date > po.expected_delivery_date
             THEN 1 ELSE 0 END
    ) AS late_orders,
    ROUND(
        100.0 * SUM(
            CASE WHEN po.actual_delivery_date IS NOT NULL
                       AND po.expected_delivery_date IS NOT NULL
                       AND po.actual_delivery_date <= po.expected_delivery_date
                 THEN 1 ELSE 0 END
        ) / NULLIF(SUM(
            CASE WHEN po.actual_delivery_date IS NOT NULL
                       AND po.expected_delivery_date IS NOT NULL
                 THEN 1 ELSE 0 END
        ), 0),
        2
    ) AS on_time_delivery_pct,
    ROUND(AVG(
        CASE WHEN po.actual_delivery_date > po.expected_delivery_date
             THEN DATEDIFF(po.actual_delivery_date, po.expected_delivery_date)
        END
    ), 2) AS average_late_days
FROM suppliers AS s
LEFT JOIN purchase_orders AS po ON po.supplier_id = s.supplier_id
GROUP BY s.supplier_id, s.supplier_name
ORDER BY s.supplier_name
"""

INVENTORY_QUERY = """
SELECT
    p.product_id,
    p.product_name,
    p.category,
    p.unit_cost,
    i.stock_on_hand,
    i.average_daily_demand,
    i.reorder_point,
    i.last_updated
FROM inventory AS i
JOIN products AS p ON p.product_id = i.product_id
ORDER BY p.product_name
"""

PURCHASE_ORDER_QUERY = """
SELECT
    po.order_id,
    po.supplier_id,
    s.supplier_name,
    po.product_id,
    p.product_name,
    po.order_date,
    po.expected_delivery_date,
    po.actual_delivery_date,
    po.quantity,
    po.unit_cost,
    po.order_status,
    CASE
        WHEN po.actual_delivery_date IS NULL THEN NULL
        ELSE DATEDIFF(po.actual_delivery_date, po.expected_delivery_date)
    END AS delivery_variance_days,
    CASE
        WHEN po.actual_delivery_date IS NULL THEN 'NOT DELIVERED'
        WHEN po.actual_delivery_date > po.expected_delivery_date THEN 'LATE'
        ELSE 'ON TIME'
    END AS delivery_performance
FROM purchase_orders AS po
JOIN suppliers AS s ON s.supplier_id = po.supplier_id
JOIN products AS p ON p.product_id = po.product_id
ORDER BY po.order_date, po.order_id
"""


def calculate_inventory_metrics(inventory: pd.DataFrame) -> pd.DataFrame:
    """Add stock cover, reorder gap, inventory value and readable risk status."""
    result = inventory.copy()
    result["stock_cover_days"] = (
        result["stock_on_hand"]
        .div(result["average_daily_demand"].replace(0, float("nan")))
        .round(2)
    )
    result["units_to_reorder"] = (
        result["reorder_point"] - result["stock_on_hand"]
    ).clip(lower=0)
    result["inventory_value"] = (
        result["stock_on_hand"] * result["unit_cost"]
    ).round(2)

    def status(row):
        demand = row["average_daily_demand"]
        if pd.isna(demand) or demand <= 0:
            return "CHECK DEMAND"
        if row["stock_on_hand"] < row["reorder_point"]:
            return "CRITICAL - BELOW REORDER"
        if row["stock_on_hand"] == row["reorder_point"]:
            return "WARNING - AT REORDER POINT"
        if pd.notna(row["stock_cover_days"]) and row["stock_cover_days"] < 7:
            return "LOW COVER"
        return "HEALTHY"

    result["inventory_status"] = result.apply(status, axis=1)
    result["replenishment_required"] = result["units_to_reorder"] > 0
    return result.sort_values(
        ["replenishment_required", "stock_cover_days"],
        ascending=[False, True],
        na_position="last",
    ).reset_index(drop=True)


def build_executive_summary(
    suppliers: pd.DataFrame,
    inventory: pd.DataFrame,
    purchase_orders: pd.DataFrame,
) -> pd.DataFrame:
    """Create a compact KPI/value table suitable for a Power BI card dataset."""
    completed = purchase_orders["actual_delivery_date"].notna()
    dated = completed & purchase_orders["expected_delivery_date"].notna()
    late = dated & (
        pd.to_datetime(purchase_orders["actual_delivery_date"])
        > pd.to_datetime(purchase_orders["expected_delivery_date"])
    )
    on_time = dated & ~late
    below_reorder = inventory["stock_on_hand"] < inventory["reorder_point"]
    low_cover = (
        inventory["stock_cover_days"].notna()
        & (inventory["stock_cover_days"] < 7)
    )

    kpis = [
        ("Total Suppliers", int(suppliers["supplier_id"].nunique())),
        ("Total Purchase Orders", int(len(purchase_orders))),
        ("Completed Deliveries", int(completed.sum())),
        ("Late Orders", int(late.sum())),
        ("On-Time Orders", int(on_time.sum())),
        ("On-Time Delivery Percentage", round(100 * on_time.sum() / dated.sum(), 2) if dated.sum() else 0.0),
        ("Products Tracked", int(inventory["product_id"].nunique())),
        ("Products Below Reorder", int(below_reorder.sum())),
        ("Products With Under 7 Days Cover", int(low_cover.sum())),
        ("Total Inventory Units", int(inventory["stock_on_hand"].sum())),
        ("Total Inventory Value", round(float(inventory["inventory_value"].sum()), 2)),
    ]
    return pd.DataFrame(kpis, columns=["metric", "value"])


def main() -> int:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    engine = create_db_engine()
    try:
        with engine.connect() as connection:
            suppliers = pd.read_sql(text(SUPPLIER_QUERY), connection)
            inventory_source = pd.read_sql(text(INVENTORY_QUERY), connection)
            purchase_orders = pd.read_sql(text(PURCHASE_ORDER_QUERY), connection)

        inventory = calculate_inventory_metrics(inventory_source)
        supplier_risks = build_supplier_risks(suppliers.copy())
        inventory_risks = build_inventory_risks(inventory_source.copy())
        risk_register = pd.concat(
            [supplier_risks, inventory_risks], ignore_index=True
        )
        priority_order = {
            "CRITICAL": 1, "HIGH RISK": 2, "HIGH": 3,
            "MEDIUM RISK": 4, "REORDER": 5, "CHECK DEMAND": 6,
            "LIMITED DATA": 7, "LOW RISK": 8, "NORMAL": 9,
        }
        risk_register["priority_rank"] = risk_register["priority"].map(priority_order)
        risk_register = risk_register.sort_values(
            ["priority_rank", "risk_score"], ascending=[True, False]
        ).reset_index(drop=True)
        risk_register.insert(0, "register_rank", range(1, len(risk_register) + 1))

        summary = build_executive_summary(suppliers, inventory, purchase_orders)

        exports = {
            "supplier_delivery_analysis.csv": suppliers,
            "inventory_risk_analysis.csv": inventory,
            "purchase_order_delivery_analysis.csv": purchase_orders,
            "unified_risk_register.csv": risk_register,
            "supplyshield_executive_summary.csv": summary,
        }
        for filename, dataframe in exports.items():
            dataframe.to_csv(OUTPUT_DIR / filename, index=False)

        print("=" * 72)
        print("SUPPLYSHIELD — DATABASE-DRIVEN ANALYTICS")
        print("=" * 72)
        print(f"Suppliers: {len(suppliers)} | Products: {len(inventory)} | Purchase orders: {len(purchase_orders)}")
        print("\nExecutive KPIs:")
        print(summary.to_string(index=False))
        print("\nSupplier performance:")
        print(suppliers.to_string(index=False))
        print("\nInventory risk:")
        print(inventory[[
            "product_id", "product_name", "stock_on_hand", "reorder_point",
            "stock_cover_days", "units_to_reorder", "inventory_status"
        ]].to_string(index=False))
        print("\nUnified risk register:")
        print(risk_register[[
            "register_rank", "risk_type", "entity_name", "priority",
            "key_indicator", "recommended_action"
        ]].to_string(index=False))
        print("\nPower BI-ready CSV exports:")
        for filename in exports:
            print(f"  outputs/{filename}")
        print("\nSource MySQL tables were only read; no database records were changed.")
        print("Note: risk scores are rule-based prioritization, not validated ML predictions.")
        return 0
    except Exception as exc:
        print(f"\nAnalytics run failed: {exc}")
        return 1
    finally:
        engine.dispose()


if __name__ == "__main__":
    raise SystemExit(main())

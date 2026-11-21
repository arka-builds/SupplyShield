import math
import pandas as pd

from unified_risk_register import build_supplier_risks, build_inventory_risks


def test_supplier_risk_uses_completed_deliveries_and_limited_sample():
    source = pd.DataFrame([
        {
            "supplier_id": "S001",
            "supplier_name": "Supplier A",
            "total_orders": 5,
            "completed_orders": 4,
            "on_time_orders": 2,
            "late_orders": 2,
            "average_late_days": 3.0,
        },
        {
            "supplier_id": "S002",
            "supplier_name": "Supplier B",
            "total_orders": 4,
            "completed_orders": 2,
            "on_time_orders": 1,
            "late_orders": 1,
            "average_late_days": 2.0,
        },
    ])
    result = build_supplier_risks(source)
    assert result.loc[0, "key_indicator"].startswith("2 late of 4 completed deliveries")
    assert result.loc[0, "priority"] in {"MEDIUM RISK", "HIGH RISK"}
    assert result.loc[1, "priority"] == "LIMITED DATA"


def test_inventory_risk_prioritizes_low_cover():
    source = pd.DataFrame([
        {
            "product_id": "P001",
            "product_name": "Control Module",
            "stock_on_hand": 20,
            "average_daily_demand": 10,
            "reorder_point": 30,
        },
        {
            "product_id": "P002",
            "product_name": "Packing Material",
            "stock_on_hand": 500,
            "average_daily_demand": 20,
            "reorder_point": 200,
        },
    ])
    result = build_inventory_risks(source)
    assert result.loc[0, "priority"] == "CRITICAL"
    assert result.loc[0, "risk_score"] == 90
    assert result.loc[1, "priority"] == "NORMAL"


def test_inventory_zero_demand_is_flagged_for_review():
    source = pd.DataFrame([
        {
            "product_id": "P003",
            "product_name": "Spare Component",
            "stock_on_hand": 10,
            "average_daily_demand": 0,
            "reorder_point": 5,
        }
    ])
    result = build_inventory_risks(source)
    assert result.loc[0, "priority"] == "CHECK DEMAND"
    assert result.loc[0, "key_indicator"] == "Demand needs review"

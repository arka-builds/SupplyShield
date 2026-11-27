import pandas as pd

from run_mysql_analytics import calculate_inventory_metrics, build_executive_summary


def test_inventory_metrics_flags_reorder_and_calculates_value_and_cover():
    source = pd.DataFrame([
        {
            "product_id": "P1", "product_name": "Adapter", "category": "Electronics",
            "unit_cost": 10.0, "stock_on_hand": 42, "average_daily_demand": 10.0,
            "reorder_point": 50, "last_updated": "2026-11-20",
        },
        {
            "product_id": "P2", "product_name": "Frame", "category": "Raw Materials",
            "unit_cost": 20.0, "stock_on_hand": 180, "average_daily_demand": 20.0,
            "reorder_point": 150, "last_updated": "2026-11-20",
        },
    ])

    result = calculate_inventory_metrics(source).set_index("product_id")

    assert result.loc["P1", "stock_cover_days"] == 4.2
    assert result.loc["P1", "units_to_reorder"] == 8
    assert result.loc["P1", "inventory_value"] == 420.0
    assert result.loc["P1", "inventory_status"] == "CRITICAL - BELOW REORDER"
    assert result.loc["P2", "inventory_status"] == "HEALTHY"


def test_inventory_zero_demand_is_reviewed_not_divided_by_zero():
    source = pd.DataFrame([
        {
            "product_id": "P3", "product_name": "Spare", "category": "Parts",
            "unit_cost": 5.0, "stock_on_hand": 10, "average_daily_demand": 0.0,
            "reorder_point": 5, "last_updated": None,
        }
    ])

    result = calculate_inventory_metrics(source)

    assert pd.isna(result.loc[0, "stock_cover_days"])
    assert result.loc[0, "inventory_status"] == "CHECK DEMAND"


def test_executive_summary_counts_completed_delivery_metrics():
    suppliers = pd.DataFrame([{"supplier_id": "S1"}, {"supplier_id": "S2"}])
    inventory = pd.DataFrame([
        {"product_id": "P1", "stock_on_hand": 4, "reorder_point": 5,
         "stock_cover_days": 2.0, "inventory_value": 40.0},
        {"product_id": "P2", "stock_on_hand": 20, "reorder_point": 10,
         "stock_cover_days": 10.0, "inventory_value": 100.0},
    ])
    orders = pd.DataFrame([
        {"actual_delivery_date": "2026-11-01", "expected_delivery_date": "2026-11-01"},
        {"actual_delivery_date": "2026-11-03", "expected_delivery_date": "2026-11-01"},
        {"actual_delivery_date": None, "expected_delivery_date": "2026-11-05"},
    ])

    result = build_executive_summary(suppliers, inventory, orders).set_index("metric")["value"]

    assert result["Total Suppliers"] == 2
    assert result["Total Purchase Orders"] == 3
    assert result["Completed Deliveries"] == 2
    assert result["Late Orders"] == 1
    assert result["On-Time Orders"] == 1
    assert result["On-Time Delivery Percentage"] == 50.0
    assert result["Products Below Reorder"] == 1
    assert result["Total Inventory Value"] == 140.0

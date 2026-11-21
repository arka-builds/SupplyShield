import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from api.main import inventory_metrics, risk_register
import pandas as pd


def test_inventory_metrics_flags_below_reorder():
    frame = pd.DataFrame([{
        "product_id": "P1", "product_name": "Adapter", "category": "Electronics",
        "unit_cost": 10, "stock_on_hand": 4, "average_daily_demand": 2,
        "reorder_point": 8, "last_updated": None,
    }])
    result = inventory_metrics(frame)
    assert result.iloc[0]["inventory_status"] == "CRITICAL"
    assert result.iloc[0]["units_to_reorder"] == 4
    assert result.iloc[0]["stock_cover_days"] == 2


def test_inventory_metrics_handles_zero_demand():
    frame = pd.DataFrame([{
        "product_id": "P1", "product_name": "Adapter", "category": "Electronics",
        "unit_cost": 10, "stock_on_hand": 4, "average_daily_demand": 0,
        "reorder_point": 8, "last_updated": None,
    }])
    result = inventory_metrics(frame)
    assert result.iloc[0]["inventory_status"] == "CHECK DEMAND"


def test_risk_register_contains_supplier_and_inventory():
    suppliers = pd.DataFrame([{
        "supplier_id": "S1", "supplier_name": "Supplier 1", "total_orders": 3,
        "completed_orders": 3, "on_time_orders": 1, "late_orders": 2,
        "average_late_days": 2,
    }])
    inventory = inventory_metrics(pd.DataFrame([{
        "product_id": "P1", "product_name": "Adapter", "category": "Electronics",
        "unit_cost": 10, "stock_on_hand": 4, "average_daily_demand": 2,
        "reorder_point": 8, "last_updated": None,
    }]))
    risks = risk_register(suppliers, inventory)
    assert set(risks["risk_type"]) == {"SUPPLIER", "INVENTORY"}

"""SupplyShield read-only analytics API."""
from __future__ import annotations

import math
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from api import crud, deps
from api.deps import get_engine
from db_connection import verify_database

PROJECT_DIR = Path(__file__).resolve().parents[1]
MODEL_PATHS = [
    PROJECT_DIR / "supplyshield_delivery_model.joblib",
    PROJECT_DIR / "delivery_delay_model.joblib",
]

import logging
import os

if os.getenv("CORS_ORIGINS") and not os.getenv("SUPPLYSHIELD_API_KEY"):
    logging.getLogger("uvicorn.error").warning(
        "CORS_ORIGINS is set but SUPPLYSHIELD_API_KEY is not: anyone who can reach this API can modify data. "
        "Set SUPPLYSHIELD_API_KEY before exposing it publicly.")

app = FastAPI(
    title="SupplyShield API",
    description="Supply chain analytics, risk intelligence and CRUD management API.",
    version="2.0.0",
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=deps.allowed_origins(),
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE"],
    allow_headers=["*"],
)

SUPPLIER_SQL = """
SELECT s.supplier_id, s.supplier_name, s.supplier_region, s.supplier_category,
       COUNT(po.order_id) AS total_orders,
       SUM(CASE WHEN po.actual_delivery_date IS NOT NULL THEN 1 ELSE 0 END) AS completed_orders,
       SUM(CASE WHEN po.actual_delivery_date IS NOT NULL
                     AND po.expected_delivery_date IS NOT NULL
                     AND po.actual_delivery_date <= po.expected_delivery_date
                THEN 1 ELSE 0 END) AS on_time_orders,
       SUM(CASE WHEN po.actual_delivery_date IS NOT NULL
                     AND po.expected_delivery_date IS NOT NULL
                     AND po.actual_delivery_date > po.expected_delivery_date
                THEN 1 ELSE 0 END) AS late_orders,
       ROUND(AVG(CASE WHEN po.actual_delivery_date > po.expected_delivery_date
                      THEN DATEDIFF(po.actual_delivery_date, po.expected_delivery_date)
                 END), 2) AS average_late_days
FROM suppliers s
LEFT JOIN purchase_orders po ON po.supplier_id = s.supplier_id
GROUP BY s.supplier_id, s.supplier_name, s.supplier_region, s.supplier_category
ORDER BY s.supplier_name
"""
INVENTORY_SQL = """
SELECT p.product_id, p.product_name, p.category, p.unit_cost,
       i.stock_on_hand, i.average_daily_demand, i.reorder_point, i.last_updated
FROM inventory i JOIN products p ON p.product_id = i.product_id
ORDER BY p.product_name
"""
ORDERS_SQL = """
SELECT po.order_id, po.supplier_id, s.supplier_name, po.product_id,
       p.product_name, po.order_date, po.expected_delivery_date,
       po.actual_delivery_date, po.quantity, po.unit_cost, po.order_status,
       CASE WHEN po.actual_delivery_date IS NULL THEN NULL
            ELSE DATEDIFF(po.actual_delivery_date, po.expected_delivery_date) END AS delivery_variance_days,
       CASE WHEN po.actual_delivery_date IS NULL THEN 'NOT DELIVERED'
            WHEN po.actual_delivery_date > po.expected_delivery_date THEN 'LATE'
            ELSE 'ON TIME' END AS delivery_performance
FROM purchase_orders po
JOIN suppliers s ON s.supplier_id = po.supplier_id
JOIN products p ON p.product_id = po.product_id
ORDER BY po.order_date DESC, po.order_id
"""

QUALITY_CHECKS = [
    ("Duplicate purchase order IDs", "SELECT order_id, COUNT(*) AS occurrences FROM purchase_orders GROUP BY order_id HAVING COUNT(*) > 1"),
    ("Missing required purchase order fields", "SELECT order_id FROM purchase_orders WHERE order_date IS NULL OR expected_delivery_date IS NULL OR order_status IS NULL"),
    ("Delivered orders without actual delivery date", "SELECT order_id FROM purchase_orders WHERE order_status = 'Delivered' AND actual_delivery_date IS NULL"),
    ("Invalid purchase order quantities or costs", "SELECT order_id FROM purchase_orders WHERE quantity IS NULL OR quantity <= 0 OR unit_cost IS NULL OR unit_cost < 0"),
    ("Delivery date before order date", "SELECT order_id FROM purchase_orders WHERE expected_delivery_date < order_date OR actual_delivery_date < order_date"),
    ("Unexpected order status", "SELECT order_id FROM purchase_orders WHERE order_status IS NULL OR order_status NOT IN ('Pending','In Transit','Delivered','Cancelled')"),
    ("Negative or missing inventory values", "SELECT product_id FROM inventory WHERE stock_on_hand IS NULL OR stock_on_hand < 0 OR average_daily_demand IS NULL OR average_daily_demand < 0 OR reorder_point IS NULL OR reorder_point < 0"),
    ("Inventory without matching product", "SELECT i.product_id FROM inventory i LEFT JOIN products p ON p.product_id=i.product_id WHERE p.product_id IS NULL"),
    ("Orders with missing supplier or product", "SELECT po.order_id FROM purchase_orders po LEFT JOIN suppliers s ON s.supplier_id=po.supplier_id LEFT JOIN products p ON p.product_id=po.product_id WHERE s.supplier_id IS NULL OR p.product_id IS NULL"),
]

def clean(value: Any):
    if value is None:
        return None
    if isinstance(value, (pd.Timestamp, datetime, date)):
        return value.isoformat()
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, (np.integer,)):
        return int(value)
    if isinstance(value, (np.floating,)):
        return None if not np.isfinite(value) else float(value)
    if isinstance(value, float) and not math.isfinite(value):
        return None
    if pd.isna(value):
        return None
    return value

def records(df: pd.DataFrame) -> list[dict]:
    return [{k: clean(v) for k, v in row.items()} for row in df.to_dict(orient="records")]

def load_data():
    with get_engine().connect() as conn:
        suppliers = pd.read_sql(text(SUPPLIER_SQL), conn)
        inventory = pd.read_sql(text(INVENTORY_SQL), conn)
        orders = pd.read_sql(text(ORDERS_SQL), conn)
    return suppliers, inventory, orders

def inventory_metrics(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    if out.empty:
        for col in ("stock_cover_days", "units_to_reorder", "inventory_value", "inventory_status"):
            out[col] = pd.Series(dtype="object")
        return out
    out["stock_cover_days"] = out["stock_on_hand"].div(
        out["average_daily_demand"].replace(0, np.nan)
    ).round(2)
    out["units_to_reorder"] = (out["reorder_point"] - out["stock_on_hand"]).clip(lower=0)
    out["inventory_value"] = (out["stock_on_hand"] * out["unit_cost"]).round(2)

    def status(row):
        demand = row["average_daily_demand"]
        if pd.isna(demand) or demand <= 0:
            return "CHECK DEMAND"
        if row["stock_on_hand"] < row["reorder_point"]:
            return "CRITICAL"
        if row["stock_on_hand"] == row["reorder_point"]:
            return "REORDER"
        if pd.notna(row["stock_cover_days"]) and row["stock_cover_days"] < 7:
            return "LOW COVER"
        return "HEALTHY"

    out["inventory_status"] = out.apply(status, axis=1)
    return out

def risk_register(suppliers: pd.DataFrame, inventory: pd.DataFrame) -> pd.DataFrame:
    items = []
    for _, row in suppliers.iterrows():
        completed = int(row.get("completed_orders") or 0)
        late = int(row.get("late_orders") or 0)
        pct = (late / completed * 100) if completed else 0.0
        avg_delay = row.get("average_late_days")
        score = round(0.6 * pct + 0.4 * min(float(avg_delay or 0), 10) * 10, 2)
        if completed < 3:
            priority, action = "LIMITED DATA", "Collect more delivery history before making a firm supplier risk decision."
        elif score >= 60:
            priority, action = "HIGH RISK", "Arrange a supplier performance review and agree corrective actions."
        elif score >= 30:
            priority, action = "MEDIUM RISK", "Monitor upcoming deliveries and discuss delay causes."
        else:
            priority, action = "LOW RISK", "Continue routine supplier monitoring."
        items.append({
            "risk_type": "SUPPLIER", "entity_id": row["supplier_id"],
            "entity_name": row["supplier_name"], "risk_score": score,
            "priority": priority, "key_indicator": f"{late} late of {completed} completed deliveries; {pct:.1f}% late",
            "recommended_action": action,
        })
    for _, row in inventory.iterrows():
        demand = row["average_daily_demand"]
        cover = row["stock_cover_days"]
        gap = int(row["units_to_reorder"])
        if pd.isna(demand) or demand <= 0:
            priority, score, action = "CHECK DEMAND", 40, "Validate average daily demand before planning replenishment."
        elif cover < 3:
            priority, score, action = "CRITICAL", 90, "Escalate urgently and arrange replenishment."
        elif cover < 7:
            priority, score, action = "HIGH", 70, "Review replenishment timing and supplier lead time."
        elif row["stock_on_hand"] <= row["reorder_point"]:
            priority, score, action = "REORDER", 50, "Review a replenishment order."
        else:
            priority, score, action = "NORMAL", 10, "Continue routine inventory monitoring."
        items.append({
            "risk_type": "INVENTORY", "entity_id": row["product_id"],
            "entity_name": row["product_name"], "risk_score": score,
            "priority": priority,
            "key_indicator": f"{cover:.2f} days cover; {gap} units below reorder point" if pd.notna(cover) else "Demand needs review",
            "recommended_action": action,
        })
    order = {"CRITICAL": 1, "HIGH RISK": 2, "HIGH": 3, "MEDIUM RISK": 4,
             "REORDER": 5, "CHECK DEMAND": 6, "LIMITED DATA": 7, "LOW RISK": 8, "NORMAL": 9}
    result = pd.DataFrame(items, columns=["risk_type", "entity_id", "entity_name", "risk_score", "priority", "key_indicator", "recommended_action"])
    result["priority_rank"] = result["priority"].map(order)
    return result.sort_values(["priority_rank", "risk_score"], ascending=[True, False]).drop(columns="priority_rank")

app.include_router(crud.router)
app.include_router(crud.public_router)


@app.get("/")
def root():
    return {"name": "SupplyShield API", "docs": "/docs", "health": "/api/health"}

@app.get("/api/health")
def health():
    try:
        return {"status": "connected", **verify_database()}
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"Database unavailable: {exc}")

@app.get("/api/overview")
def overview():
    try:
        suppliers, inv_source, orders = load_data()
        inv = inventory_metrics(inv_source)
        completed = orders["actual_delivery_date"].notna()
        dated = completed & orders["expected_delivery_date"].notna()
        late = dated & (pd.to_datetime(orders["actual_delivery_date"]) > pd.to_datetime(orders["expected_delivery_date"]))
        on_time = dated & ~late
        total = int(len(orders))
        full_risks = risk_register(suppliers, inv)
        return {
            "kpis": {
                "suppliers": int(suppliers["supplier_id"].nunique()),
                "purchase_orders": total,
                "completed_orders": int(completed.sum()),
                "late_orders": int(late.sum()),
                "on_time_pct": round(float(on_time.sum() / dated.sum() * 100), 1) if dated.sum() else 0,
                "critical_inventory": int((inv["inventory_status"] == "CRITICAL").sum()),
                "inventory_value": round(float(inv["inventory_value"].sum()), 2),
                "products": int(inv["product_id"].nunique()),
            },
            "supplier_performance": records(suppliers),
            "inventory_status": records(inv),
            "recent_orders": records(orders.head(8)),
            "risk_register": records(full_risks.head(8)),
            "risk_counts": full_risks["priority"].value_counts().rename_axis("name").reset_index(name="value").to_dict(orient="records"),
        }
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"Could not load overview: {exc}")

@app.get("/api/suppliers")
def get_suppliers(search: str | None = None):
    try:
        suppliers, _, _ = load_data()
        if search:
            suppliers = suppliers[suppliers["supplier_name"].str.contains(search, case=False, na=False, regex=False)]
        suppliers["on_time_delivery_pct"] = (
            suppliers["on_time_orders"].div(suppliers["completed_orders"].replace(0, np.nan)).mul(100).round(1)
        )
        suppliers["late_delivery_pct"] = (
            suppliers["late_orders"].div(suppliers["completed_orders"].replace(0, np.nan)).mul(100).round(1)
        )
        return {"items": records(suppliers)}
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"Could not load suppliers: {exc}")

@app.get("/api/inventory")
def get_inventory(search: str | None = None, status: str | None = None):
    try:
        _, inventory, _ = load_data()
        result = inventory_metrics(inventory)
        if search:
            result = result[result["product_name"].str.contains(search, case=False, na=False, regex=False)]
        if status:
            result = result[result["inventory_status"] == status]
        return {"items": records(result)}
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"Could not load inventory: {exc}")

@app.get("/api/orders")
def get_orders(search: str | None = None, performance: str | None = None):
    try:
        _, _, orders = load_data()
        if search:
            mask = orders.astype(str).apply(lambda col: col.str.contains(search, case=False, na=False, regex=False)).any(axis=1)
            orders = orders[mask]
        if performance:
            orders = orders[orders["delivery_performance"] == performance.upper()]
        return {"items": records(orders)}
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"Could not load orders: {exc}")

@app.get("/api/risks")
def get_risks(priority: str | None = None):
    try:
        suppliers, inv_source, _ = load_data()
        inv = inventory_metrics(inv_source)
        risks = risk_register(suppliers, inv)
        if priority:
            risks = risks[risks["priority"] == priority.upper()]
        return {"items": records(risks)}
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"Could not load risk register: {exc}")

@app.get("/api/quality")
def get_quality():
    results = []
    try:
        with get_engine().connect() as conn:
            for name, query in QUALITY_CHECKS:
                count = len(pd.read_sql(text(query), conn))
                results.append({"check": name, "issues": count, "status": "PASS" if count == 0 else "REVIEW"})
        return {"checks": results, "passed": sum(x["status"] == "PASS" for x in results),
                "review": sum(x["status"] != "PASS" for x in results),
                "total_issues": sum(x["issues"] for x in results)}
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"Could not run data quality checks: {exc}")

@app.get("/api/model")
def model_status():
    metadata_file = PROJECT_DIR / "supplyshield_model_metadata.json"
    try:
        import json
        metadata = json.loads(metadata_file.read_text(encoding="utf-8"))
    except Exception:
        metadata = {"status": "Metadata unavailable"}
    available = any(p.exists() for p in MODEL_PATHS)
    return {
        "available": available,
        "metadata": metadata,
        "message": "Prototype trained on synthetic labels; not validated for real-world prediction."
    }

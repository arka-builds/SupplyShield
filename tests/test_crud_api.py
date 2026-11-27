"""End-to-end CRUD tests against a throw-away MySQL/MariaDB database.

Uses the DB_* credentials from .env, creates a separate ``supplyshield_test``
database from database_setup.sql, and drops it afterwards. The tests are skipped
automatically when MySQL is not reachable, so the offline suite still passes.
"""
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL

TEST_DB = "supplyshield_test"


def _admin_engine(database=None):
    from db_connection import get_database_settings
    s = get_database_settings()
    url = URL.create("mysql+mysqlconnector", username=s["user"], password=s["password"],
                     host=s["host"], port=s["port"], database=database)
    return create_engine(url, pool_pre_ping=True, connect_args={"connection_timeout": 3})


@pytest.fixture(scope="module")
def client():
    try:
        admin = _admin_engine()
        with admin.connect() as c:
            c.execute(text("SELECT 1"))
    except Exception as exc:  # no MySQL configured/reachable
        pytest.skip(f"MySQL not available: {exc}")

    sql = (ROOT / "database_setup.sql").read_text(encoding="utf-8")
    sql = re.sub(r"CREATE DATABASE IF NOT EXISTS supplyshield;\s*USE supplyshield;", "", sql)
    with admin.begin() as c:
        c.execute(text(f"DROP DATABASE IF EXISTS {TEST_DB}"))
        c.execute(text(f"CREATE DATABASE {TEST_DB}"))
    engine = _admin_engine(TEST_DB)
    with engine.begin() as c:
        no_comments = re.sub(r"^--.*$", "", sql, flags=re.M)
        for stmt in [x.strip() for x in no_comments.split(";") if x.strip()]:
            c.execute(text(stmt))

    from fastapi.testclient import TestClient
    from api import deps, main  # noqa: F401
    deps.get_engine.cache_clear()
    original = deps.get_engine
    deps.get_engine = lambda: engine  # crud/main resolve this at call time
    main.get_engine = lambda: engine
    try:
        yield TestClient(main.app)
    finally:
        deps.get_engine = original
        engine.dispose()
        with admin.begin() as c:
            c.execute(text(f"DROP DATABASE IF EXISTS {TEST_DB}"))
        admin.dispose()


ORDER = {"supplier_id": "S001", "product_id": "P001", "order_date": "2026-03-01",
         "expected_delivery_date": "2026-03-08", "actual_delivery_date": None,
         "quantity": 50, "unit_cost": 35.0, "order_status": "Pending"}


def test_supplier_crud(client):
    r = client.post("/api/suppliers", json={"supplier_name": "Acme", "supplier_region": "East", "supplier_category": "Packaging"})
    assert r.status_code == 201 and r.json()["supplier_id"] == "S005"
    r = client.put("/api/suppliers/S005", json={"supplier_name": "Acme Ltd", "supplier_region": "West", "supplier_category": "Packaging"})
    assert r.status_code == 200
    items = client.get("/api/suppliers?search=acme").json()["items"]
    assert items[0]["supplier_name"] == "Acme Ltd" and items[0]["supplier_region"] == "West"
    assert client.delete("/api/suppliers/S005").status_code == 200
    assert client.delete("/api/suppliers/S005").status_code == 404


def test_supplier_validation_and_conflicts(client):
    assert client.post("/api/suppliers", json={"supplier_name": " ", "supplier_region": "E", "supplier_category": "C"}).status_code == 422
    dup = {"supplier_id": "S001", "supplier_name": "X", "supplier_region": "E", "supplier_category": "C"}
    assert client.post("/api/suppliers", json=dup).status_code == 409
    # S001 has orders -> cannot delete
    r = client.delete("/api/suppliers/S001")
    assert r.status_code == 409 and "purchase order" in r.json()["detail"]
    assert client.put("/api/suppliers/S001", json={**dup, "supplier_id": "S999"}).status_code == 400


def test_product_crud_and_protection(client):
    r = client.post("/api/products", json={"product_name": "Widget", "category": "Parts", "unit_cost": 12.5})
    assert r.status_code == 201
    pid = r.json()["product_id"]
    assert client.put(f"/api/products/{pid}", json={"product_name": "Widget 2", "category": "Parts", "unit_cost": 15}).status_code == 200
    assert any(p["product_name"] == "Widget 2" for p in client.get("/api/products?search=widget").json()["items"])
    assert client.post("/api/products", json={"product_name": "Bad", "category": "x", "unit_cost": -1}).status_code == 422
    assert client.delete(f"/api/products/{pid}").status_code == 200
    assert client.delete("/api/products/P001").status_code == 409


def test_order_crud_and_rules(client):
    r = client.post("/api/orders", json=ORDER)
    assert r.status_code == 201
    oid = r.json()["order_id"]
    # Delivered requires an actual date
    assert client.put(f"/api/orders/{oid}", json={**ORDER, "order_status": "Delivered"}).status_code == 422
    ok = {**ORDER, "order_status": "Delivered", "actual_delivery_date": "2026-03-10"}
    assert client.put(f"/api/orders/{oid}", json=ok).status_code == 200
    row = next(o for o in client.get(f"/api/orders?search={oid}").json()["items"] if o["order_id"] == oid)
    assert row["delivery_performance"] == "LATE" and row["delivery_variance_days"] == 2
    # rule violations
    assert client.post("/api/orders", json={**ORDER, "quantity": 0}).status_code == 422
    assert client.post("/api/orders", json={**ORDER, "expected_delivery_date": "2026-02-01"}).status_code == 422
    assert client.post("/api/orders", json={**ORDER, "supplier_id": "NOPE"}).status_code == 404
    assert client.put("/api/orders/NOPE", json=ORDER).status_code == 404
    assert client.delete(f"/api/orders/{oid}").status_code == 200


def test_inventory_crud(client):
    pid = client.post("/api/products", json={"product_name": "Bolt", "category": "Parts", "unit_cost": 1}).json()["product_id"]
    body = {"product_id": pid, "stock_on_hand": 100, "average_daily_demand": 10, "reorder_point": 30}
    assert client.post("/api/inventory", json=body).status_code == 201
    assert client.post("/api/inventory", json=body).status_code == 409
    assert client.delete(f"/api/products/{pid}").status_code == 409  # still stocked
    assert client.put(f"/api/inventory/{pid}", json={"stock_on_hand": 5, "average_daily_demand": 10, "reorder_point": 30}).status_code == 200
    row = next(i for i in client.get("/api/inventory?search=bolt").json()["items"] if i["product_id"] == pid)
    assert row["inventory_status"] == "CRITICAL"
    assert client.post("/api/inventory", json={**body, "product_id": "P404", "stock_on_hand": -1}).status_code == 422
    assert client.delete(f"/api/inventory/{pid}").status_code == 200
    assert client.delete(f"/api/products/{pid}").status_code == 200


def test_reads_after_writes_and_search_safety(client):
    ov = client.get("/api/overview").json()
    assert sum(x["value"] for x in ov["risk_counts"]) == ov["kpis"]["suppliers"] + ov["kpis"]["products"]
    assert client.get("/api/orders?search=(").status_code == 200   # regex chars are literal
    assert client.get("/api/quality").json()["review"] == 0
    assert "suppliers" in client.get("/api/lookups").json()


def test_api_key_protects_writes(client, monkeypatch):
    monkeypatch.setenv("SUPPLYSHIELD_API_KEY", "secret")
    body = {"supplier_name": "K", "supplier_region": "E", "supplier_category": "C"}
    assert client.post("/api/suppliers", json=body).status_code == 401
    assert client.post("/api/suppliers", json=body, headers={"X-API-Key": "wrong"}).status_code == 401
    r = client.post("/api/suppliers", json=body, headers={"X-API-Key": "secret"})
    assert r.status_code == 201
    assert client.get("/api/suppliers").status_code == 200  # reads stay open
    client.delete(f"/api/suppliers/{r.json()['supplier_id']}", headers={"X-API-Key": "secret"})

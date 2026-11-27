"""Create / read / update / delete endpoints for the four SupplyShield tables.

All writes use parameterised SQL inside a transaction, validate input before it
reaches MySQL, and translate MySQL constraint errors into clear HTTP responses.
"""
from __future__ import annotations

import re
from datetime import date
from typing import Literal, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError, IntegrityError

from api import deps

router = APIRouter(prefix="/api", tags=["CRUD"], dependencies=[Depends(deps.require_write_access)])
# Lookups are harmless reads used to fill form dropdowns; no key needed.
public_router = APIRouter(prefix="/api", tags=["CRUD"])

OrderStatus = Literal["Pending", "In Transit", "Delivered", "Cancelled"]
ID_PATTERN = re.compile(r"^[A-Za-z0-9_-]{1,10}$")
ORDER_ID_PATTERN = re.compile(r"^[A-Za-z0-9_-]{1,20}$")


# ----------------------------------------------------------------- helpers
def _engine():
    # Resolved at call time so tests can swap the engine factory.
    return deps.get_engine()


def _text(value: str, label: str, max_len: int) -> str:
    value = (value or "").strip()
    if not value:
        raise ValueError(f"{label} is required.")
    if len(value) > max_len:
        raise ValueError(f"{label} must be at most {max_len} characters.")
    return value


def _db_error(exc: Exception) -> HTTPException:
    """Map MySQL errors to friendly HTTP errors."""
    code = getattr(getattr(exc, "orig", None), "errno", None)
    if code == 1062:
        return HTTPException(409, "A record with this ID already exists.")
    if code == 1451:
        return HTTPException(409, "This record is still referenced by other records (orders, inventory or products). Remove or reassign those first.")
    if code == 1452:
        return HTTPException(400, "The selected supplier or product does not exist.")
    if code in (3819, 4025):
        return HTTPException(400, "A value violates a database rule (quantity must be > 0, costs and stock must not be negative, status must be valid).")
    return HTTPException(503, "Database error. Check that MySQL is running and try again.")


def _next_id(conn, table: str, column: str, prefix: str, width: int) -> str:
    """Generate the next sequential ID such as S005 / P012 / PO1011."""
    rows = conn.execute(text(f"SELECT {column} FROM {table} WHERE {column} LIKE :p"), {"p": f"{prefix}%"}).scalars().all()
    numbers = [int(r[len(prefix):]) for r in rows if r[len(prefix):].isdigit()]
    return f"{prefix}{(max(numbers) + 1 if numbers else 1):0{width}d}"


def _require_exists(conn, table: str, column: str, value: str, label: str):
    found = conn.execute(text(f"SELECT 1 FROM {table} WHERE {column} = :v"), {"v": value}).first()
    if not found:
        raise HTTPException(404, f"{label} '{value}' was not found.")


def _run(action):
    """Run a DB action in a transaction, mapping DB errors."""
    try:
        with _engine().begin() as conn:
            return action(conn)
    except HTTPException:
        raise
    except (IntegrityError, DBAPIError) as exc:
        raise _db_error(exc) from exc


# ------------------------------------------------------------------ models
class Base(BaseModel):
    model_config = ConfigDict(extra="forbid")


class SupplierIn(Base):
    supplier_id: Optional[str] = None
    supplier_name: str
    supplier_region: str
    supplier_category: str

    @field_validator("supplier_id")
    @classmethod
    def _id(cls, v):
        if v is None or not v.strip():
            return None
        v = v.strip()
        if not ID_PATTERN.match(v):
            raise ValueError("Supplier ID may contain letters, numbers, - and _ (max 10 characters).")
        return v

    @field_validator("supplier_name")
    @classmethod
    def _name(cls, v): return _text(v, "Supplier name", 100)

    @field_validator("supplier_region", "supplier_category")
    @classmethod
    def _short(cls, v): return _text(v, "This field", 50)


class ProductIn(Base):
    product_id: Optional[str] = None
    product_name: str
    category: str
    unit_cost: float = Field(ge=0, le=9_999_999_999)

    @field_validator("product_id")
    @classmethod
    def _id(cls, v):
        if v is None or not v.strip():
            return None
        v = v.strip()
        if not ID_PATTERN.match(v):
            raise ValueError("Product ID may contain letters, numbers, - and _ (max 10 characters).")
        return v

    @field_validator("product_name")
    @classmethod
    def _name(cls, v): return _text(v, "Product name", 100)

    @field_validator("category")
    @classmethod
    def _cat(cls, v): return _text(v, "Category", 50)


class OrderIn(Base):
    order_id: Optional[str] = None
    supplier_id: str
    product_id: str
    order_date: date
    expected_delivery_date: date
    actual_delivery_date: Optional[date] = None
    quantity: int = Field(gt=0, le=2_000_000_000)
    unit_cost: float = Field(ge=0, le=9_999_999_999)
    order_status: OrderStatus

    @field_validator("order_id")
    @classmethod
    def _id(cls, v):
        if v is None or not v.strip():
            return None
        v = v.strip()
        if not ORDER_ID_PATTERN.match(v):
            raise ValueError("Order ID may contain letters, numbers, - and _ (max 20 characters).")
        return v

    @model_validator(mode="after")
    def _dates_and_status(self):
        if self.expected_delivery_date < self.order_date:
            raise ValueError("Expected delivery date cannot be before the order date.")
        if self.actual_delivery_date is not None and self.actual_delivery_date < self.order_date:
            raise ValueError("Actual delivery date cannot be before the order date.")
        if self.order_status == "Delivered" and self.actual_delivery_date is None:
            raise ValueError("A Delivered order needs an actual delivery date.")
        if self.order_status != "Delivered" and self.actual_delivery_date is not None:
            raise ValueError("Only Delivered orders can have an actual delivery date.")
        return self


class InventoryIn(Base):
    product_id: Optional[str] = None
    stock_on_hand: int = Field(ge=0, le=2_000_000_000)
    average_daily_demand: float = Field(ge=0, le=99_999_999)
    reorder_point: int = Field(ge=0, le=2_000_000_000)


# ------------------------------------------------------------------ lookups
@public_router.get("/lookups")
def lookups():
    """Suppliers, products and enumerations used to populate form dropdowns."""
    try:
        with _engine().connect() as conn:
            suppliers = conn.execute(text("SELECT supplier_id, supplier_name FROM suppliers ORDER BY supplier_name")).mappings().all()
            products = conn.execute(text("SELECT product_id, product_name, unit_cost FROM products ORDER BY product_name")).mappings().all()
            stocked = conn.execute(text("SELECT product_id FROM inventory")).scalars().all()
        return {
            "suppliers": [dict(s) for s in suppliers],
            "products": [{**dict(p), "unit_cost": float(p["unit_cost"])} for p in products],
            "stocked_product_ids": list(stocked),
            "order_statuses": ["Pending", "In Transit", "Delivered", "Cancelled"],
        }
    except (IntegrityError, DBAPIError) as exc:
        raise _db_error(exc) from exc


# ---------------------------------------------------------------- suppliers
@router.post("/suppliers", status_code=201)
def create_supplier(body: SupplierIn):
    def action(conn):
        sid = body.supplier_id or _next_id(conn, "suppliers", "supplier_id", "S", 3)
        conn.execute(text("INSERT INTO suppliers (supplier_id, supplier_name, supplier_region, supplier_category) VALUES (:id,:n,:r,:c)"),
                     {"id": sid, "n": body.supplier_name, "r": body.supplier_region, "c": body.supplier_category})
        return {"supplier_id": sid, "message": "Supplier created."}
    return _run(action)


@router.put("/suppliers/{supplier_id}")
def update_supplier(supplier_id: str, body: SupplierIn):
    if body.supplier_id and body.supplier_id != supplier_id:
        raise HTTPException(400, "The supplier ID cannot be changed.")
    def action(conn):
        _require_exists(conn, "suppliers", "supplier_id", supplier_id, "Supplier")
        conn.execute(text("UPDATE suppliers SET supplier_name=:n, supplier_region=:r, supplier_category=:c WHERE supplier_id=:id"),
                     {"id": supplier_id, "n": body.supplier_name, "r": body.supplier_region, "c": body.supplier_category})
        return {"supplier_id": supplier_id, "message": "Supplier updated."}
    return _run(action)


@router.delete("/suppliers/{supplier_id}")
def delete_supplier(supplier_id: str):
    def action(conn):
        _require_exists(conn, "suppliers", "supplier_id", supplier_id, "Supplier")
        orders = conn.execute(text("SELECT COUNT(*) FROM purchase_orders WHERE supplier_id=:id"), {"id": supplier_id}).scalar_one()
        if orders:
            raise HTTPException(409, f"Cannot delete: this supplier has {orders} purchase order(s). Delete or reassign them first.")
        conn.execute(text("DELETE FROM suppliers WHERE supplier_id=:id"), {"id": supplier_id})
        return {"supplier_id": supplier_id, "message": "Supplier deleted."}
    return _run(action)


# ----------------------------------------------------------------- products
@public_router.get("/products")
def list_products(search: Optional[str] = None):
    sql = "SELECT product_id, product_name, category, unit_cost FROM products"
    params: dict = {}
    if search:
        sql += " WHERE product_name LIKE :s OR category LIKE :s OR product_id LIKE :s"
        params["s"] = f"%{search}%"
    sql += " ORDER BY product_name"
    try:
        with _engine().connect() as conn:
            rows = conn.execute(text(sql), params).mappings().all()
        return {"items": [{**dict(r), "unit_cost": float(r["unit_cost"])} for r in rows]}
    except (IntegrityError, DBAPIError) as exc:
        raise _db_error(exc) from exc


@router.post("/products", status_code=201)
def create_product(body: ProductIn):
    def action(conn):
        pid = body.product_id or _next_id(conn, "products", "product_id", "P", 3)
        conn.execute(text("INSERT INTO products (product_id, product_name, category, unit_cost) VALUES (:id,:n,:c,:u)"),
                     {"id": pid, "n": body.product_name, "c": body.category, "u": body.unit_cost})
        return {"product_id": pid, "message": "Product created."}
    return _run(action)


@router.put("/products/{product_id}")
def update_product(product_id: str, body: ProductIn):
    if body.product_id and body.product_id != product_id:
        raise HTTPException(400, "The product ID cannot be changed.")
    def action(conn):
        _require_exists(conn, "products", "product_id", product_id, "Product")
        conn.execute(text("UPDATE products SET product_name=:n, category=:c, unit_cost=:u WHERE product_id=:id"),
                     {"id": product_id, "n": body.product_name, "c": body.category, "u": body.unit_cost})
        return {"product_id": product_id, "message": "Product updated."}
    return _run(action)


@router.delete("/products/{product_id}")
def delete_product(product_id: str):
    def action(conn):
        _require_exists(conn, "products", "product_id", product_id, "Product")
        orders = conn.execute(text("SELECT COUNT(*) FROM purchase_orders WHERE product_id=:id"), {"id": product_id}).scalar_one()
        if orders:
            raise HTTPException(409, f"Cannot delete: this product is used by {orders} purchase order(s).")
        stocked = conn.execute(text("SELECT COUNT(*) FROM inventory WHERE product_id=:id"), {"id": product_id}).scalar_one()
        if stocked:
            raise HTTPException(409, "Cannot delete: this product has an inventory record. Delete the inventory record first.")
        conn.execute(text("DELETE FROM products WHERE product_id=:id"), {"id": product_id})
        return {"product_id": product_id, "message": "Product deleted."}
    return _run(action)


# ------------------------------------------------------------------- orders
_ORDER_COLS = "supplier_id=:supplier_id, product_id=:product_id, order_date=:order_date, expected_delivery_date=:expected_delivery_date, actual_delivery_date=:actual_delivery_date, quantity=:quantity, unit_cost=:unit_cost, order_status=:order_status"


def _order_params(body: OrderIn) -> dict:
    return body.model_dump(exclude={"order_id"})


@router.post("/orders", status_code=201)
def create_order(body: OrderIn):
    def action(conn):
        _require_exists(conn, "suppliers", "supplier_id", body.supplier_id, "Supplier")
        _require_exists(conn, "products", "product_id", body.product_id, "Product")
        oid = body.order_id or _next_id(conn, "purchase_orders", "order_id", "PO", 4)
        conn.execute(text("INSERT INTO purchase_orders (order_id, supplier_id, product_id, order_date, expected_delivery_date, actual_delivery_date, quantity, unit_cost, order_status) "
                          "VALUES (:order_id,:supplier_id,:product_id,:order_date,:expected_delivery_date,:actual_delivery_date,:quantity,:unit_cost,:order_status)"),
                     {**_order_params(body), "order_id": oid})
        return {"order_id": oid, "message": "Purchase order created."}
    return _run(action)


@router.put("/orders/{order_id}")
def update_order(order_id: str, body: OrderIn):
    if body.order_id and body.order_id != order_id:
        raise HTTPException(400, "The order ID cannot be changed.")
    def action(conn):
        _require_exists(conn, "purchase_orders", "order_id", order_id, "Purchase order")
        _require_exists(conn, "suppliers", "supplier_id", body.supplier_id, "Supplier")
        _require_exists(conn, "products", "product_id", body.product_id, "Product")
        conn.execute(text(f"UPDATE purchase_orders SET {_ORDER_COLS} WHERE order_id=:order_id"), {**_order_params(body), "order_id": order_id})
        return {"order_id": order_id, "message": "Purchase order updated."}
    return _run(action)


@router.delete("/orders/{order_id}")
def delete_order(order_id: str):
    def action(conn):
        _require_exists(conn, "purchase_orders", "order_id", order_id, "Purchase order")
        conn.execute(text("DELETE FROM purchase_orders WHERE order_id=:id"), {"id": order_id})
        return {"order_id": order_id, "message": "Purchase order deleted."}
    return _run(action)


# ---------------------------------------------------------------- inventory
@router.post("/inventory", status_code=201)
def create_inventory(body: InventoryIn):
    if not body.product_id:
        raise HTTPException(400, "Choose a product for the inventory record.")
    def action(conn):
        _require_exists(conn, "products", "product_id", body.product_id, "Product")
        conn.execute(text("INSERT INTO inventory (product_id, stock_on_hand, average_daily_demand, reorder_point, last_updated) VALUES (:p,:s,:d,:r,CURDATE())"),
                     {"p": body.product_id, "s": body.stock_on_hand, "d": body.average_daily_demand, "r": body.reorder_point})
        return {"product_id": body.product_id, "message": "Inventory record created."}
    try:
        return _run(action)
    except HTTPException as exc:
        if exc.status_code == 409 and "already exists" in str(exc.detail):
            raise HTTPException(409, "This product already has an inventory record. Edit it instead.")
        raise


@router.put("/inventory/{product_id}")
def update_inventory(product_id: str, body: InventoryIn):
    if body.product_id and body.product_id != product_id:
        raise HTTPException(400, "The product of an inventory record cannot be changed.")
    def action(conn):
        _require_exists(conn, "inventory", "product_id", product_id, "Inventory record")
        conn.execute(text("UPDATE inventory SET stock_on_hand=:s, average_daily_demand=:d, reorder_point=:r, last_updated=CURDATE() WHERE product_id=:p"),
                     {"p": product_id, "s": body.stock_on_hand, "d": body.average_daily_demand, "r": body.reorder_point})
        return {"product_id": product_id, "message": "Inventory record updated."}
    return _run(action)


@router.delete("/inventory/{product_id}")
def delete_inventory(product_id: str):
    def action(conn):
        _require_exists(conn, "inventory", "product_id", product_id, "Inventory record")
        conn.execute(text("DELETE FROM inventory WHERE product_id=:p"), {"p": product_id})
        return {"product_id": product_id, "message": "Inventory record deleted."}
    return _run(action)

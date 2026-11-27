"""Read-only diagnostics for the SupplyShield MySQL schema and data."""
from __future__ import annotations

import pandas as pd
from sqlalchemy import text

from db_connection import create_db_engine

EXPECTED_TABLES = ("suppliers", "products", "purchase_orders", "inventory")


def main() -> int:
    engine = None
    try:
        engine = create_db_engine()
        with engine.connect() as connection:
            print("=" * 72)
            print("SUPPLYSHIELD — MYSQL DATA DIAGNOSTICS")
            print("=" * 72)
            db_name = connection.execute(text("SELECT DATABASE()")).scalar_one()
            print(f"Database: {db_name}\n")

            existing = set(connection.execute(text("""
                SELECT TABLE_NAME
                FROM information_schema.tables
                WHERE table_schema = DATABASE()
            """)).scalars())
            missing = sorted(set(EXPECTED_TABLES) - existing)
            if missing:
                print("FAIL | Missing required tables: " + ", ".join(missing))
                return 1

            print("PASS | All four required tables exist")
            counts = {}
            for table in EXPECTED_TABLES:
                counts[table] = int(connection.execute(
                    text(f"SELECT COUNT(*) FROM `{table}`")
                ).scalar_one())
                print(f"PASS | {table}: {counts[table]} row(s)")

            checks = [
                ("Purchase orders with unknown suppliers", """
                    SELECT COUNT(*) FROM purchase_orders po
                    LEFT JOIN suppliers s ON s.supplier_id = po.supplier_id
                    WHERE s.supplier_id IS NULL
                """),
                ("Purchase orders with unknown products", """
                    SELECT COUNT(*) FROM purchase_orders po
                    LEFT JOIN products p ON p.product_id = po.product_id
                    WHERE p.product_id IS NULL
                """),
                ("Inventory rows with unknown products", """
                    SELECT COUNT(*) FROM inventory i
                    LEFT JOIN products p ON p.product_id = i.product_id
                    WHERE p.product_id IS NULL
                """),
                ("Delivered orders missing actual delivery date", """
                    SELECT COUNT(*) FROM purchase_orders
                    WHERE order_status = 'Delivered' AND actual_delivery_date IS NULL
                """),
            ]
            print("\nData integrity checks:")
            for label, query in checks:
                issue_count = int(connection.execute(text(query)).scalar_one())
                print(f"{'PASS' if issue_count == 0 else 'WARN'} | {label}: {issue_count}")

            preview = pd.read_sql(text("""
                SELECT order_id, supplier_id, product_id, order_status,
                       expected_delivery_date, actual_delivery_date
                FROM purchase_orders
                ORDER BY order_date, order_id
                LIMIT 5
            """), connection)
            print("\nPurchase order preview:")
            print(preview.to_string(index=False))

            if sum(counts.values()) == 0:
                print("\nWARNING | Tables exist but contain no records. Load approved data or the demo seed rows.")
            else:
                print("\nDatabase connectivity and read-only diagnostics completed.")
        return 0
    except Exception as exc:
        print(f"\nDIAGNOSTICS FAILED: {exc}")
        return 1
    finally:
        if engine is not None:
            engine.dispose()


if __name__ == "__main__":
    raise SystemExit(main())

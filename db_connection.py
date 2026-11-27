"""Shared, validated MySQL connection configuration for SupplyShield."""
from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine, URL

PROJECT_DIR = Path(__file__).resolve().parent
load_dotenv(PROJECT_DIR / ".env")


def get_database_settings() -> dict[str, object]:
    """Read and validate required MySQL settings from the project .env file."""
    user = os.getenv("DB_USER", "").strip()
    password = os.getenv("DB_PASSWORD", "")
    host = os.getenv("DB_HOST", "127.0.0.1").strip() or "127.0.0.1"
    database = os.getenv("DB_NAME", "supplyshield").strip() or "supplyshield"

    try:
        port = int(os.getenv("DB_PORT", "3306"))
    except ValueError as exc:
        raise ValueError("DB_PORT must be a valid integer, usually 3306.") from exc

    if not 1 <= port <= 65535:
        raise ValueError("DB_PORT must be between 1 and 65535.")
    if not user:
        raise ValueError("DB_USER is missing. Copy .env.example to .env and set your MySQL username.")
    if not password or password == "CHANGE_ME":
        raise ValueError("DB_PASSWORD is missing or still set to CHANGE_ME in .env.")

    return {"user": user, "password": password, "host": host,
            "port": port, "database": database}


def create_db_engine() -> Engine:
    """Create a pooled MySQL engine; credentials are never printed."""
    settings = get_database_settings()
    url = URL.create(
        "mysql+mysqlconnector",
        username=str(settings["user"]),
        password=str(settings["password"]),
        host=str(settings["host"]),
        port=int(settings["port"]),
        database=str(settings["database"]),
    )
    connect_args: dict[str, object] = {"connection_timeout": 5}
    # Hosted MySQL (RDS, Aiven, Railway, ...) usually requires TLS. Set DB_SSL_CA to the
    # provider's CA bundle path, or DB_SSL=true to use the system trust store.
    ssl_ca = os.getenv("DB_SSL_CA", "").strip()
    if ssl_ca:
        connect_args.update({"ssl_ca": ssl_ca, "ssl_verify_cert": True})
    elif os.getenv("DB_SSL", "").strip().lower() in {"1", "true", "yes"}:
        connect_args["ssl_disabled"] = False
    return create_engine(
        url,
        pool_pre_ping=True,
        pool_recycle=1800,
        connect_args=connect_args,
    )


def verify_database() -> dict[str, object]:
    """Connect and verify the expected schema and its four core tables."""
    engine = create_db_engine()
    required_tables = ("suppliers", "products", "purchase_orders", "inventory")
    try:
        with engine.connect() as connection:
            database_name = connection.execute(text("SELECT DATABASE()")).scalar_one()
            version = connection.execute(text("SELECT VERSION()")).scalar_one()
            rows: dict[str, int] = {}
            for table in required_tables:
                # Table names are constants from this module, not user input.
                rows[table] = int(connection.execute(text(f"SELECT COUNT(*) FROM `{table}`")).scalar_one())
        return {"database": database_name, "version": version, "table_rows": rows}
    finally:
        engine.dispose()

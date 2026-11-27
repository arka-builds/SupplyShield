"""Shared dependencies for the SupplyShield API: one pooled engine + write auth."""
from __future__ import annotations

import hmac
import os
from functools import lru_cache

from fastapi import Header, HTTPException
from sqlalchemy.engine import Engine

from db_connection import create_db_engine


@lru_cache(maxsize=1)
def get_engine() -> Engine:
    """Return one process-wide pooled engine (created lazily on first use)."""
    return create_db_engine()


def require_write_access(x_api_key: str | None = Header(default=None)) -> None:
    """Protect create/update/delete endpoints.

    If the SUPPLYSHIELD_API_KEY environment variable is set, every write request
    must send a matching ``X-API-Key`` header. If it is not set (local development)
    writes are open, which is only appropriate on localhost.
    """
    expected = os.getenv("SUPPLYSHIELD_API_KEY", "")
    if not expected:
        return
    if not x_api_key or not hmac.compare_digest(x_api_key, expected):
        raise HTTPException(status_code=401, detail="A valid API key is required for changes.")


def allowed_origins() -> list[str]:
    """CORS origins: local Vite defaults plus comma-separated CORS_ORIGINS."""
    origins = ["http://localhost:5173", "http://127.0.0.1:5173"]
    extra = os.getenv("CORS_ORIGINS", "")
    origins += [o.strip().rstrip("/") for o in extra.split(",") if o.strip()]
    return origins

"""Check prediction exports and optional live MySQL connectivity."""
from __future__ import annotations

from pathlib import Path

import pandas as pd
from dotenv import load_dotenv

from db_connection import get_database_settings, verify_database

load_dotenv(Path(__file__).resolve().parent / ".env")
PREDICTIONS_FILE = Path(__file__).resolve().parent / "supplyshield_batch_predictions.csv"


def check_predictions() -> bool:
    if not PREDICTIONS_FILE.exists():
        print(f"FAIL | Prediction CSV missing: {PREDICTIONS_FILE.name}")
        return False

    df = pd.read_csv(PREDICTIONS_FILE)
    required = {
        "order_id", "supplier_id", "product_id",
        "predicted_was_late", "predicted_late_probability",
        "predicted_outcome", "data_source",
    }
    missing = required - set(df.columns)
    checks = {
        "Required prediction columns": not missing,
        "Non-empty prediction export": not df.empty,
        "Unique order IDs": df["order_id"].is_unique if "order_id" in df else False,
        "Prediction labels are 0/1": df["predicted_was_late"].isin([0, 1]).all()
            if "predicted_was_late" in df else False,
        "Probabilities are between 0 and 1": df["predicted_late_probability"].between(0, 1).all()
            if "predicted_late_probability" in df else False,
        "Rows clearly labelled as demo": (df["data_source"] == "SYNTHETIC_DEMO").all()
            if "data_source" in df else False,
    }
    for label, passed in checks.items():
        print(f"{'PASS' if passed else 'FAIL'} | {label}")
    if missing:
        print("Missing columns:", ", ".join(sorted(missing)))
    return all(checks.values())


def check_mysql() -> bool | None:
    try:
        get_database_settings()
    except ValueError as exc:
        print(f"SKIP | MySQL not configured: {exc}")
        return None
    try:
        result = verify_database()
        counts = result["table_rows"]
        print(f"PASS | MySQL connected to database: {result['database']}")
        for table, count in counts.items():
            print(f"PASS | {table}: {count} row(s)")
        return True
    except Exception as error:
        print(f"WARNING | MySQL connection/schema check failed: {error}")
        return False


def main() -> int:
    print("=" * 65)
    print("SUPPLYSHIELD — INTEGRATION CHECK")
    print("=" * 65)
    prediction_ok = check_predictions()
    mysql_result = check_mysql()
    print("\nIntegration summary:")
    print(f"Prediction export: {'PASS' if prediction_ok else 'FAIL'}")
    print(f"MySQL: {'PASS' if mysql_result else 'SKIPPED' if mysql_result is None else 'FAIL'}")
    print("These checks verify connectivity and file structure, not model accuracy.")
    return 0 if prediction_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())

"""Verify SupplyShield's configured MySQL database and core tables."""
from db_connection import verify_database


def main() -> int:
    print("=" * 65)
    print("SUPPLYSHIELD — MYSQL CONNECTION TEST")
    print("=" * 65)
    try:
        result = verify_database()
    except Exception as exc:
        print("MYSQL CHECK FAILED")
        print(f"Reason: {exc}")
        print("Check that MySQL Server is running and that your .env settings are correct.")
        return 1

    print("Connection: SUCCESS")
    print(f"Database:   {result['database']}")
    print(f"Server:     {result['version']}")
    print("\nCore table row counts:")
    for table, count in result["table_rows"].items():
        print(f"  {table:<18} {count:>6}")
    print("\nSchema verification: PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

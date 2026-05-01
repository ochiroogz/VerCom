"""DATABASE_SCHEMA.sql-ийг apply хийдэг idempotent script.

Usage:
    python scripts/apply_schema.py          # apply + seed
    python scripts/apply_schema.py --reset  # DROP бүх хүснэгт + re-apply
"""
from __future__ import annotations

import argparse
import os
import re
import sys
from pathlib import Path

from dotenv import load_dotenv

sys.stdout.reconfigure(encoding="utf-8")
load_dotenv(override=True)


PROJECT_ROOT = Path(__file__).resolve().parents[1]
SCHEMA_PATH = PROJECT_ROOT / "DATABASE_SCHEMA.sql"


def split_batches(sql: str) -> list[str]:
    """Split on GO lines (case-insensitive, whitespace-tolerant)."""
    batches = re.split(r"(?im)^\s*GO\s*$", sql)
    return [b.strip() for b in batches if b.strip()]


def main() -> int:
    parser = argparse.ArgumentParser(description="Apply VerCom schema")
    parser.add_argument("--reset", action="store_true", help="Drop all tables first")
    args = parser.parse_args()

    import pyodbc

    conn_str = os.getenv("MSSQL_CONNECTION_STRING")
    if not conn_str:
        print("[FAIL] MSSQL_CONNECTION_STRING not set in .env")
        return 1

    if not SCHEMA_PATH.exists():
        print(f"[FAIL] Schema file not found: {SCHEMA_PATH}")
        return 1

    sql = SCHEMA_PATH.read_text(encoding="utf-8")
    batches = split_batches(sql)
    print(f"Found {len(batches)} SQL batch(es) in schema.")

    conn = pyodbc.connect(conn_str, timeout=10)
    conn.autocommit = True
    cur = conn.cursor()

    try:
        if args.reset:
            print("\n--- RESET: dropping all user tables ---")
            cur.execute(
                """
                DECLARE @sql NVARCHAR(MAX) = N'';
                SELECT @sql += 'ALTER TABLE ' + QUOTENAME(SCHEMA_NAME(schema_id)) + '.' + QUOTENAME(OBJECT_NAME(parent_object_id)) + ' DROP CONSTRAINT ' + QUOTENAME(name) + ';' + CHAR(10)
                  FROM sys.foreign_keys;
                SELECT @sql += 'DROP TABLE ' + QUOTENAME(SCHEMA_NAME(schema_id)) + '.' + QUOTENAME(name) + ';' + CHAR(10)
                  FROM sys.tables;
                EXEC sp_executesql @sql;
                """
            )
            print("  [OK] dropped")

        for i, batch in enumerate(batches, 1):
            short = batch.split("\n")[0][:70]
            try:
                cur.execute(batch)
                print(f"  [OK] batch {i}/{len(batches)}: {short}")
            except pyodbc.Error as e:
                msg = str(e)
                if "There is already an object named" in msg or "already exists" in msg:
                    print(f"  [SKIP] batch {i}: object exists")
                else:
                    print(f"  [FAIL] batch {i}: {short}")
                    print(f"         → {msg[:300]}")
                    return 2

        cur.execute(
            "SELECT TABLE_NAME FROM INFORMATION_SCHEMA.TABLES WHERE TABLE_TYPE='BASE TABLE' ORDER BY TABLE_NAME"
        )
        tables = [row[0] for row in cur.fetchall()]
        print(f"\nTables now in DB ({len(tables)}): {', '.join(tables)}")

        cur.execute("SELECT BrandID, BrandCode, BrandName, TaxType, YouthExempt, ActiveSince FROM Brands ORDER BY BrandID")
        print("\nBrands seed:")
        for r in cur.fetchall():
            print(f"  #{r[0]} {r[1]:<10} {r[2]:<10} tax={r[3]} youth={bool(r[4])} since={r[5]}")

        cur.execute(
            "SELECT b.BrandCode, bp.Platform, bp.EntryStatus, bp.LiveSince "
            "FROM BrandPlatforms bp JOIN Brands b ON bp.BrandID = b.BrandID "
            "ORDER BY b.BrandCode, bp.PriorityRank"
        )
        print("\nBrandPlatforms seed:")
        for r in cur.fetchall():
            print(f"  {r[0]:<10} {r[1]:<12} {r[2]:<10} since={r[3] or '-'}")

    finally:
        conn.close()

    print("\n[OK] Schema apply complete.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

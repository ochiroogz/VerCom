"""run_migration.py — Run a SQL migration file with interactive sa credentials.

Usage:
    # Interactive prompt for sa password (no history exposure):
    python scripts/run_migration.py deploy/sql/03-seasonal-keywords-spring-fall.sql

    # From env var:
    $env:SA_PASSWORD="..."
    python scripts/run_migration.py deploy/sql/03-...sql

Зорилго:
    DDL-үүдийг `sa`-гаар run хийж, app user-ийг аюулгүй байлгах.
    Password-г chat-д дамжилгүй, prompt-оор ч юм уу env var-аар уншина.
"""
from __future__ import annotations

import argparse
import getpass
import os
import re
import sys
from pathlib import Path

from dotenv import load_dotenv

sys.stdout.reconfigure(encoding="utf-8")


def build_sa_connection_string(password: str) -> str:
    """Turn the app connection string into an sa connection string."""
    load_dotenv()
    base = os.getenv("MSSQL_CONNECTION_STRING", "")
    if not base:
        print("[FAIL] MSSQL_CONNECTION_STRING not set in .env")
        sys.exit(1)

    # Replace UID + PWD with sa + provided password.
    parts = [p.strip() for p in base.split(";") if p.strip()]
    new_parts = []
    has_uid = has_pwd = False
    for p in parts:
        if p.lower().startswith("uid="):
            new_parts.append("UID=sa")
            has_uid = True
        elif p.lower().startswith("pwd="):
            new_parts.append(f"PWD={password}")
            has_pwd = True
        else:
            new_parts.append(p)
    if not has_uid:
        new_parts.append("UID=sa")
    if not has_pwd:
        new_parts.append(f"PWD={password}")
    return ";".join(new_parts) + ";"


def split_batches(sql: str) -> list[str]:
    batches = re.split(r"(?im)^\s*GO\s*$", sql)
    return [b.strip() for b in batches if b.strip()]


def main() -> int:
    parser = argparse.ArgumentParser(description="Run a SQL migration as sa")
    parser.add_argument("file", type=str, help="Path to .sql file")
    args = parser.parse_args()

    sql_path = Path(args.file)
    if not sql_path.exists():
        print(f"[FAIL] File not found: {sql_path}")
        return 1

    import pyodbc

    # Get sa password — prefer env var, fall back to interactive prompt
    pwd = os.getenv("SA_PASSWORD")
    if not pwd:
        print("SA_PASSWORD env var not set. Please type sa password (hidden):")
        pwd = getpass.getpass("sa password: ")
    if not pwd:
        print("[FAIL] No password provided.")
        return 1

    conn_str = build_sa_connection_string(pwd)
    try:
        conn = pyodbc.connect(conn_str, timeout=15)
    except pyodbc.Error as e:
        print(f"[FAIL] sa connection failed: {str(e)[:200]}")
        return 2

    # IMPORTANT: clear the password from memory ASAP (best-effort).
    pwd = "x" * 64  # noqa: F841

    conn.autocommit = True
    cur = conn.cursor()

    sql = sql_path.read_text(encoding="utf-8")
    batches = split_batches(sql)
    print(f"[INFO] {len(batches)} SQL batch(es) in {sql_path.name}")

    success = failed = 0
    for i, batch in enumerate(batches, 1):
        short = batch.splitlines()[0].strip()[:70]
        try:
            cur.execute(batch)
            # Print any PRINT output from the batch (caught via cursor messages)
            while cur.nextset():
                pass
            success += 1
            if i % 10 == 0 or i == len(batches):
                print(f"  [OK] batch {i}/{len(batches)}")
        except pyodbc.Error as e:
            msg = str(e)[:250]
            if "already exists" in msg or "There is already an object" in msg:
                print(f"  [SKIP] batch {i}: object exists")
                success += 1
            else:
                print(f"  [FAIL] batch {i}: {short}")
                print(f"         -> {msg}")
                failed += 1

    # Try to read server's PRINT messages via last resultset (may be empty)
    print("\n[INFO] Migration finished:")
    print(f"  success: {success}")
    print(f"  failed:  {failed}")

    conn.close()
    return 0 if failed == 0 else 3


if __name__ == "__main__":
    sys.exit(main())

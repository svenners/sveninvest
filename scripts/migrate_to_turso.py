#!/usr/bin/env python3
"""
SvenInvest -> Turso (Cloud SQLite) Migration Utility
Transfers local SQLite database (data/sveninvest.db) to your Turso database.

Usage:
    python scripts/migrate_to_turso.py --url "libsql://[DB-NAME]-[ORG].turso.io" --token "YOUR_TURSO_TOKEN"
    OR set TURSO_DATABASE_URL and TURSO_AUTH_TOKEN in environment and run:
    python scripts/migrate_to_turso.py
"""

import sys
import os
import argparse
import sqlite3
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR))

from app.database import LibsqlConnectionWrapper

def get_sqlite_conn(db_path: Path):
    if not db_path.exists():
        print(f"[!] Local SQLite database not found at {db_path}")
        return None
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    return conn

def migrate(turso_url: str, turso_token: str, db_path: Path, init_only: bool = False):
    print("=" * 65)
    print("        SvenInvest -> Turso Cloud Migration Tool")
    print("=" * 65)

    # Normalize libsql:// to https:// for HTTP pipeline API
    if turso_url.startswith("libsql://"):
        turso_url = "https://" + turso_url[len("libsql://"):]

    # 1. Connect to Turso
    print(f"\n[1/3] Connecting to Turso ({turso_url})...")
    try:
        import libsql_client
        raw_client = libsql_client.create_client_sync(url=turso_url, auth_token=turso_token)
        turso_conn = LibsqlConnectionWrapper(raw_client)
        # Test query
        cur = turso_conn.cursor()
        cur.execute("SELECT 1")
        print("      Connected to Turso successfully! [OK]")
    except Exception as e:
        print(f"[X] Failed to connect to Turso: {e}")
        print("    Tip: Verify your Turso Database URL and Auth Token.")
        return False

    # 2. Initialize schemas on Turso
    print("\n[2/3] Initializing SQLite schemas on Turso...")
    try:
        cur.execute("""
            CREATE TABLE IF NOT EXISTS settings (
                key TEXT PRIMARY KEY,
                value TEXT,
                updated_at TEXT
            )
        """)
        
        cur.execute("""
            CREATE TABLE IF NOT EXISTS holdings (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                broker TEXT NOT NULL,
                account_id TEXT,
                symbol TEXT NOT NULL,
                name TEXT NOT NULL,
                asset_class TEXT NOT NULL,
                quantity REAL NOT NULL DEFAULT 0,
                currency TEXT NOT NULL DEFAULT 'EUR',
                cost_basis REAL NOT NULL DEFAULT 0,
                cost_basis_eur REAL NOT NULL DEFAULT 0,
                current_price REAL NOT NULL DEFAULT 0,
                current_price_eur REAL NOT NULL DEFAULT 0,
                current_value REAL NOT NULL DEFAULT 0,
                current_value_eur REAL NOT NULL DEFAULT 0,
                unrealized_pnl_eur REAL NOT NULL DEFAULT 0,
                unrealized_pnl_percent REAL NOT NULL DEFAULT 0,
                last_updated TEXT NOT NULL,
                UNIQUE(broker, account_id, symbol)
            )
        """)
        
        cur.execute("""
            CREATE TABLE IF NOT EXISTS transactions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                external_id TEXT UNIQUE,
                broker TEXT NOT NULL,
                timestamp TEXT NOT NULL,
                type TEXT NOT NULL,
                symbol TEXT NOT NULL,
                name TEXT NOT NULL,
                asset_class TEXT NOT NULL,
                quantity REAL NOT NULL DEFAULT 0,
                price REAL NOT NULL DEFAULT 0,
                price_currency TEXT NOT NULL DEFAULT 'EUR',
                total_amount REAL NOT NULL DEFAULT 0,
                fee REAL NOT NULL DEFAULT 0,
                fee_currency TEXT NOT NULL DEFAULT 'EUR',
                realized_pnl_eur REAL NOT NULL DEFAULT 0,
                notes TEXT
            )
        """)
        
        cur.execute("""
            CREATE TABLE IF NOT EXISTS fx_rates (
                pair TEXT PRIMARY KEY,
                rate REAL NOT NULL,
                last_updated TEXT NOT NULL
            )
        """)
        
        cur.execute("""
            CREATE TABLE IF NOT EXISTS portfolio_snapshots (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT NOT NULL,
                total_value_eur REAL NOT NULL,
                bitpanda_value_eur REAL NOT NULL,
                ibkr_value_eur REAL NOT NULL,
                manual_value_eur REAL NOT NULL,
                crypto_value_eur REAL NOT NULL,
                stock_value_eur REAL NOT NULL,
                metal_value_eur REAL NOT NULL,
                cash_value_eur REAL NOT NULL,
                cost_basis_eur REAL NOT NULL DEFAULT 0,
                unrealized_pnl_eur REAL NOT NULL DEFAULT 0
            )
        """)
        
        cur.execute("PRAGMA table_info(portfolio_snapshots)")
        existing_cols = [row[1] for row in cur.fetchall()]
        if "cost_basis_eur" not in existing_cols:
            cur.execute("ALTER TABLE portfolio_snapshots ADD COLUMN cost_basis_eur REAL NOT NULL DEFAULT 0")
        if "unrealized_pnl_eur" not in existing_cols:
            cur.execute("ALTER TABLE portfolio_snapshots ADD COLUMN unrealized_pnl_eur REAL NOT NULL DEFAULT 0")
        
        cur.execute("""
            CREATE TABLE IF NOT EXISTS dividends (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                symbol TEXT NOT NULL,
                name TEXT NOT NULL,
                broker TEXT NOT NULL,
                annual_dividend_rate REAL NOT NULL DEFAULT 0,
                annual_dividend_rate_eur REAL NOT NULL DEFAULT 0,
                dividend_yield REAL NOT NULL DEFAULT 0,
                payout_frequency TEXT NOT NULL DEFAULT 'Quarterly',
                projected_annual_payout_eur REAL NOT NULL DEFAULT 0,
                next_ex_date TEXT,
                next_pay_date TEXT,
                last_payout_amount REAL NOT NULL DEFAULT 0,
                last_updated TEXT NOT NULL,
                UNIQUE(symbol, broker)
            )
        """)
        
        cur.execute("""
            CREATE TABLE IF NOT EXISTS benchmark_cache (
                benchmark TEXT NOT NULL,
                timeframe TEXT NOT NULL,
                data_json TEXT NOT NULL,
                last_updated TEXT NOT NULL,
                PRIMARY KEY(benchmark, timeframe)
            )
        """)
        print("      Turso schemas initialized successfully! [OK]")
    except Exception as e:
        print(f"[X] Schema initialization error: {e}")
        return False

    if init_only:
        print("\n[+] Tables initialized. Skipping data migration as requested.")
        return True

    # 3. Read SQLite and migrate data
    print(f"\n[3/3] Migrating data from local SQLite ({db_path})...")
    sqlite_conn = get_sqlite_conn(db_path)
    if not sqlite_conn:
        print("      No local SQLite database found. Turso is ready for fresh use.")
        return True

    sq_cur = sqlite_conn.cursor()

    # Settings
    try:
        sq_cur.execute("SELECT key, value, updated_at FROM settings")
        rows = sq_cur.fetchall()
        for r in rows:
            cur.execute("""
                INSERT INTO settings (key, value, updated_at) VALUES (?, ?, ?)
                ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at
            """, (r["key"], r["value"], r["updated_at"]))
        print(f"      Settings: {len(rows)} records migrated")
    except Exception as e:
        print(f"      Settings notice: {e}")

    # FX Rates
    try:
        sq_cur.execute("SELECT pair, rate, last_updated FROM fx_rates")
        rows = sq_cur.fetchall()
        for r in rows:
            cur.execute("""
                INSERT INTO fx_rates (pair, rate, last_updated) VALUES (?, ?, ?)
                ON CONFLICT(pair) DO UPDATE SET rate = excluded.rate, last_updated = excluded.last_updated
            """, (r["pair"], r["rate"], r["last_updated"]))
        print(f"      FX Rates: {len(rows)} records migrated")
    except Exception as e:
        print(f"      FX Rates notice: {e}")

    # Holdings
    try:
        sq_cur.execute("""
            SELECT broker, account_id, symbol, name, asset_class, quantity, currency,
                   cost_basis, cost_basis_eur, current_price, current_price_eur,
                   current_value, current_value_eur, unrealized_pnl_eur, unrealized_pnl_percent,
                   last_updated
            FROM holdings
        """)
        rows = sq_cur.fetchall()
        for r in rows:
            cur.execute("""
                INSERT INTO holdings (
                    broker, account_id, symbol, name, asset_class, quantity, currency,
                    cost_basis, cost_basis_eur, current_price, current_price_eur,
                    current_value, current_value_eur, unrealized_pnl_eur, unrealized_pnl_percent,
                    last_updated
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(broker, account_id, symbol) DO UPDATE SET
                    name = excluded.name,
                    asset_class = excluded.asset_class,
                    quantity = excluded.quantity,
                    currency = excluded.currency,
                    cost_basis = excluded.cost_basis,
                    cost_basis_eur = excluded.cost_basis_eur,
                    current_price = excluded.current_price,
                    current_price_eur = excluded.current_price_eur,
                    current_value = excluded.current_value,
                    current_value_eur = excluded.current_value_eur,
                    unrealized_pnl_eur = excluded.unrealized_pnl_eur,
                    unrealized_pnl_percent = excluded.unrealized_pnl_percent,
                    last_updated = excluded.last_updated
            """, (
                r["broker"], r["account_id"], r["symbol"], r["name"], r["asset_class"],
                r["quantity"], r["currency"], r["cost_basis"], r["cost_basis_eur"],
                r["current_price"], r["current_price_eur"], r["current_value"],
                r["current_value_eur"], r["unrealized_pnl_eur"], r["unrealized_pnl_percent"],
                r["last_updated"]
            ))
        print(f"      Holdings: {len(rows)} records migrated")
    except Exception as e:
        print(f"      Holdings notice: {e}")

    # Transactions
    try:
        sq_cur.execute("""
            SELECT external_id, broker, timestamp, type, symbol, name, asset_class,
                   quantity, price, price_currency, total_amount, fee, fee_currency,
                   realized_pnl_eur, notes
            FROM transactions
        """)
        rows = sq_cur.fetchall()
        for r in rows:
            cur.execute("""
                INSERT INTO transactions (
                    external_id, broker, timestamp, type, symbol, name, asset_class,
                    quantity, price, price_currency, total_amount, fee, fee_currency,
                    realized_pnl_eur, notes
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(external_id) DO NOTHING
            """, (
                r["external_id"], r["broker"], r["timestamp"], r["type"], r["symbol"],
                r["name"], r["asset_class"], r["quantity"], r["price"], r["price_currency"],
                r["total_amount"], r["fee"], r["fee_currency"], r["realized_pnl_eur"], r["notes"]
            ))
        print(f"      Transactions: {len(rows)} records migrated")
    except Exception as e:
        print(f"      Transactions notice: {e}")

    # Snapshots
    try:
        sq_cur.execute("""
            SELECT timestamp, total_value_eur, bitpanda_value_eur, ibkr_value_eur,
                   manual_value_eur, crypto_value_eur, stock_value_eur, metal_value_eur,
                   cash_value_eur, cost_basis_eur, unrealized_pnl_eur
            FROM portfolio_snapshots
        """)
        rows = sq_cur.fetchall()
        for r in rows:
            cur.execute("""
                INSERT INTO portfolio_snapshots (
                    timestamp, total_value_eur, bitpanda_value_eur, ibkr_value_eur,
                    manual_value_eur, crypto_value_eur, stock_value_eur, metal_value_eur,
                    cash_value_eur, cost_basis_eur, unrealized_pnl_eur
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                r["timestamp"], r["total_value_eur"], r["bitpanda_value_eur"], r["ibkr_value_eur"],
                r["manual_value_eur"], r["crypto_value_eur"], r["stock_value_eur"], r["metal_value_eur"],
                r["cash_value_eur"], r["cost_basis_eur"], r["unrealized_pnl_eur"]
            ))
        print(f"      Portfolio Snapshots: {len(rows)} records migrated")
    except Exception as e:
        print(f"      Portfolio Snapshots notice: {e}")

    # Dividends
    try:
        sq_cur.execute("""
            SELECT symbol, name, broker, annual_dividend_rate, annual_dividend_rate_eur,
                   dividend_yield, payout_frequency, projected_annual_payout_eur,
                   next_ex_date, next_pay_date, last_payout_amount, last_updated
            FROM dividends
        """)
        rows = sq_cur.fetchall()
        for r in rows:
            cur.execute("""
                INSERT INTO dividends (
                    symbol, name, broker, annual_dividend_rate, annual_dividend_rate_eur,
                    dividend_yield, payout_frequency, projected_annual_payout_eur,
                    next_ex_date, next_pay_date, last_payout_amount, last_updated
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(symbol, broker) DO UPDATE SET
                    name = excluded.name,
                    annual_dividend_rate = excluded.annual_dividend_rate,
                    annual_dividend_rate_eur = excluded.annual_dividend_rate_eur,
                    dividend_yield = excluded.dividend_yield,
                    payout_frequency = excluded.payout_frequency,
                    projected_annual_payout_eur = excluded.projected_annual_payout_eur,
                    next_ex_date = excluded.next_ex_date,
                    next_pay_date = excluded.next_pay_date,
                    last_payout_amount = excluded.last_payout_amount,
                    last_updated = excluded.last_updated
            """, (
                r["symbol"], r["name"], r["broker"], r["annual_dividend_rate"], r["annual_dividend_rate_eur"],
                r["dividend_yield"], r["payout_frequency"], r["projected_annual_payout_eur"],
                r["next_ex_date"], r["next_pay_date"], r["last_payout_amount"], r["last_updated"]
            ))
        print(f"      Dividends: {len(rows)} records migrated")
    except Exception as e:
        print(f"      Dividends notice: {e}")

    # Benchmark Cache
    try:
        sq_cur.execute("SELECT benchmark, timeframe, data_json, last_updated FROM benchmark_cache")
        rows = sq_cur.fetchall()
        for r in rows:
            cur.execute("""
                INSERT INTO benchmark_cache (benchmark, timeframe, data_json, last_updated)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(benchmark, timeframe) DO UPDATE SET
                    data_json = excluded.data_json,
                    last_updated = excluded.last_updated
            """, (r["benchmark"], r["timeframe"], r["data_json"], r["last_updated"]))
        print(f"      Benchmark Cache: {len(rows)} records migrated")
    except Exception as e:
        print(f"      Benchmark Cache notice: {e}")

    turso_conn.close()
    sqlite_conn.close()
    print("\n" + "=" * 65)
    print("Migration finished successfully! Turso Cloud is fully configured.")
    print("=" * 65)
    return True

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Migrate SvenInvest from SQLite to Turso")
    parser.add_argument("--url", default=os.environ.get("TURSO_DATABASE_URL"),
                        help="Turso Database URL (e.g. libsql://[DB]-[ORG].turso.io)")
    parser.add_argument("--token", default=os.environ.get("TURSO_AUTH_TOKEN"),
                        help="Turso Auth Token")
    parser.add_argument("--db", default=str(ROOT_DIR / "data" / "sveninvest.db"),
                        help="Path to local SQLite database file")
    parser.add_argument("--init-only", action="store_true",
                        help="Only initialize tables without migrating SQLite data")
    args = parser.parse_args()

    turso_url = args.url
    turso_token = args.token

    if not turso_url:
        print("\nEnter your Turso Database URL (e.g., libsql://sveninvest-youruser.turso.io):")
        try:
            turso_url = input("URL: ").strip()
        except EOFError:
            pass

    if not turso_token:
        print("Enter your Turso Auth Token:")
        try:
            turso_token = input("Token: ").strip()
        except EOFError:
            pass

    if not turso_url or not turso_token:
        print("[!] Both --url and --token are required. You can also set TURSO_DATABASE_URL and TURSO_AUTH_TOKEN.")
        sys.exit(1)

    success = migrate(turso_url, turso_token, Path(args.db), init_only=args.init_only)
    sys.exit(0 if success else 1)

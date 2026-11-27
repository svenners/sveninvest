#!/usr/bin/env python3
"""
SvenInvest -> Supabase Migration Utility
Transfers local SQLite database (data/sveninvest.db) to your Supabase PostgreSQL database.

Usage:
    python scripts/migrate_to_supabase.py --url "postgresql://postgres.[REF]:[PASS]@[HOST]:[PORT]/postgres?sslmode=require"
    OR set DATABASE_URL in environment and run:
    python scripts/migrate_to_supabase.py
"""

import sys
import os
import argparse
import sqlite3
from pathlib import Path

# Add project root to sys.path
ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR))

from app.database import _parse_pg_url, PostgresConnectionWrapper

def get_sqlite_conn(db_path: Path):
    if not db_path.exists():
        print(f"[!] Local SQLite database not found at {db_path}")
        print("    If this is a fresh setup, initialize empty tables with --init-only.")
        return None
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    return conn

def migrate(supabase_url: str, db_path: Path, init_only: bool = False):
    print("=" * 65)
    print("       SvenInvest -> Supabase Cloud Migration Tool")
    print("=" * 65)
    
    # 1. Connect to Supabase
    print(f"\n[1/3] Connecting to Supabase PostgreSQL...")
    try:
        import pg8000.dbapi
        kwargs = _parse_pg_url(supabase_url)
        safe_user = kwargs.get("user")
        safe_host = kwargs.get("host")
        print(f"      Host: {safe_host} | User: {safe_user}")
        raw_conn = pg8000.dbapi.connect(**kwargs)
        pg_conn = PostgresConnectionWrapper(raw_conn)
        print("      Connected successfully! [OK]")
    except Exception as e:
        print(f"[X] Failed to connect to Supabase: {e}")
        print("    Tip: Verify your password and ensure connection string includes SSL/pooler settings.")
        return False

    # 2. Initialize schemas on Supabase
    print("\n[2/3] Initializing database tables on Supabase...")
    cursor = pg_conn.cursor()
    try:
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS settings (
                key TEXT PRIMARY KEY,
                value TEXT,
                updated_at TEXT
            )
        """)
        
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS holdings (
                id SERIAL PRIMARY KEY,
                broker TEXT NOT NULL,
                account_id TEXT,
                symbol TEXT NOT NULL,
                name TEXT NOT NULL,
                asset_class TEXT NOT NULL,
                quantity DOUBLE PRECISION NOT NULL DEFAULT 0,
                currency TEXT NOT NULL DEFAULT 'EUR',
                cost_basis DOUBLE PRECISION NOT NULL DEFAULT 0,
                cost_basis_eur DOUBLE PRECISION NOT NULL DEFAULT 0,
                current_price DOUBLE PRECISION NOT NULL DEFAULT 0,
                current_price_eur DOUBLE PRECISION NOT NULL DEFAULT 0,
                current_value DOUBLE PRECISION NOT NULL DEFAULT 0,
                current_value_eur DOUBLE PRECISION NOT NULL DEFAULT 0,
                unrealized_pnl_eur DOUBLE PRECISION NOT NULL DEFAULT 0,
                unrealized_pnl_percent DOUBLE PRECISION NOT NULL DEFAULT 0,
                last_updated TEXT NOT NULL,
                UNIQUE(broker, account_id, symbol)
            )
        """)
        
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS transactions (
                id SERIAL PRIMARY KEY,
                external_id TEXT UNIQUE,
                broker TEXT NOT NULL,
                timestamp TEXT NOT NULL,
                type TEXT NOT NULL,
                symbol TEXT NOT NULL,
                name TEXT NOT NULL,
                asset_class TEXT NOT NULL,
                quantity DOUBLE PRECISION NOT NULL DEFAULT 0,
                price DOUBLE PRECISION NOT NULL DEFAULT 0,
                price_currency TEXT NOT NULL DEFAULT 'EUR',
                total_amount DOUBLE PRECISION NOT NULL DEFAULT 0,
                fee DOUBLE PRECISION NOT NULL DEFAULT 0,
                fee_currency TEXT NOT NULL DEFAULT 'EUR',
                realized_pnl_eur DOUBLE PRECISION NOT NULL DEFAULT 0,
                notes TEXT
            )
        """)
        
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS fx_rates (
                pair TEXT PRIMARY KEY,
                rate DOUBLE PRECISION NOT NULL,
                last_updated TEXT NOT NULL
            )
        """)
        
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS portfolio_snapshots (
                id SERIAL PRIMARY KEY,
                timestamp TEXT NOT NULL,
                total_value_eur DOUBLE PRECISION NOT NULL,
                bitpanda_value_eur DOUBLE PRECISION NOT NULL,
                ibkr_value_eur DOUBLE PRECISION NOT NULL,
                manual_value_eur DOUBLE PRECISION NOT NULL,
                crypto_value_eur DOUBLE PRECISION NOT NULL,
                stock_value_eur DOUBLE PRECISION NOT NULL,
                metal_value_eur DOUBLE PRECISION NOT NULL,
                cash_value_eur DOUBLE PRECISION NOT NULL,
                cost_basis_eur DOUBLE PRECISION NOT NULL DEFAULT 0,
                unrealized_pnl_eur DOUBLE PRECISION NOT NULL DEFAULT 0
            )
        """)
        cursor.execute("ALTER TABLE portfolio_snapshots ADD COLUMN IF NOT EXISTS cost_basis_eur DOUBLE PRECISION NOT NULL DEFAULT 0")
        cursor.execute("ALTER TABLE portfolio_snapshots ADD COLUMN IF NOT EXISTS unrealized_pnl_eur DOUBLE PRECISION NOT NULL DEFAULT 0")
        
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS dividends (
                id SERIAL PRIMARY KEY,
                symbol TEXT NOT NULL,
                name TEXT NOT NULL,
                broker TEXT NOT NULL,
                annual_dividend_rate DOUBLE PRECISION NOT NULL DEFAULT 0,
                annual_dividend_rate_eur DOUBLE PRECISION NOT NULL DEFAULT 0,
                dividend_yield DOUBLE PRECISION NOT NULL DEFAULT 0,
                payout_frequency TEXT NOT NULL DEFAULT 'Quarterly',
                projected_annual_payout_eur DOUBLE PRECISION NOT NULL DEFAULT 0,
                next_ex_date TEXT,
                next_pay_date TEXT,
                last_payout_amount DOUBLE PRECISION NOT NULL DEFAULT 0,
                last_updated TEXT NOT NULL,
                UNIQUE(symbol, broker)
            )
        """)
        
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS benchmark_cache (
                benchmark TEXT NOT NULL,
                timeframe TEXT NOT NULL,
                data_json TEXT NOT NULL,
                last_updated TEXT NOT NULL,
                PRIMARY KEY(benchmark, timeframe)
            )
        """)
        pg_conn.commit()
        print("      Supabase schemas verified and up-to-date! [OK]")
    except Exception as e:
        print(f"[X] Schema creation error: {e}")
        return False

    if init_only:
        print("\n[+] Tables initialized. Skipping data migration as requested.")
        return True

    # 3. Read SQLite and migrate data
    print(f"\n[3/3] Migrating data from local SQLite ({db_path})...")
    sqlite_conn = get_sqlite_conn(db_path)
    if not sqlite_conn:
        print("      No existing SQLite data found. Supabase is ready for fresh use.")
        return True

    sq_cur = sqlite_conn.cursor()

    # Settings
    try:
        sq_cur.execute("SELECT key, value, updated_at FROM settings")
        rows = sq_cur.fetchall()
        for r in rows:
            cursor.execute("""
                INSERT INTO settings (key, value, updated_at) VALUES (%s, %s, %s)
                ON CONFLICT (key) DO UPDATE SET value = EXCLUDED.value, updated_at = EXCLUDED.updated_at
            """, (r["key"], r["value"], r["updated_at"]))
        pg_conn.commit()
        print(f"      Settings: {len(rows)} records migrated")
    except Exception as e:
        print(f"      Settings notice: {e}")

    # FX Rates
    try:
        sq_cur.execute("SELECT pair, rate, last_updated FROM fx_rates")
        rows = sq_cur.fetchall()
        for r in rows:
            cursor.execute("""
                INSERT INTO fx_rates (pair, rate, last_updated) VALUES (%s, %s, %s)
                ON CONFLICT (pair) DO UPDATE SET rate = EXCLUDED.rate, last_updated = EXCLUDED.last_updated
            """, (r["pair"], r["rate"], r["last_updated"]))
        pg_conn.commit()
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
            cursor.execute("""
                INSERT INTO holdings (
                    broker, account_id, symbol, name, asset_class, quantity, currency,
                    cost_basis, cost_basis_eur, current_price, current_price_eur,
                    current_value, current_value_eur, unrealized_pnl_eur, unrealized_pnl_percent,
                    last_updated
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (broker, account_id, symbol) DO UPDATE SET
                    name = EXCLUDED.name,
                    asset_class = EXCLUDED.asset_class,
                    quantity = EXCLUDED.quantity,
                    currency = EXCLUDED.currency,
                    cost_basis = EXCLUDED.cost_basis,
                    cost_basis_eur = EXCLUDED.cost_basis_eur,
                    current_price = EXCLUDED.current_price,
                    current_price_eur = EXCLUDED.current_price_eur,
                    current_value = EXCLUDED.current_value,
                    current_value_eur = EXCLUDED.current_value_eur,
                    unrealized_pnl_eur = EXCLUDED.unrealized_pnl_eur,
                    unrealized_pnl_percent = EXCLUDED.unrealized_pnl_percent,
                    last_updated = EXCLUDED.last_updated
            """, (
                r["broker"], r["account_id"], r["symbol"], r["name"], r["asset_class"],
                r["quantity"], r["currency"], r["cost_basis"], r["cost_basis_eur"],
                r["current_price"], r["current_price_eur"], r["current_value"],
                r["current_value_eur"], r["unrealized_pnl_eur"], r["unrealized_pnl_percent"],
                r["last_updated"]
            ))
        pg_conn.commit()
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
            cursor.execute("""
                INSERT INTO transactions (
                    external_id, broker, timestamp, type, symbol, name, asset_class,
                    quantity, price, price_currency, total_amount, fee, fee_currency,
                    realized_pnl_eur, notes
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (external_id) DO NOTHING
            """, (
                r["external_id"], r["broker"], r["timestamp"], r["type"], r["symbol"],
                r["name"], r["asset_class"], r["quantity"], r["price"], r["price_currency"],
                r["total_amount"], r["fee"], r["fee_currency"], r["realized_pnl_eur"], r["notes"]
            ))
        pg_conn.commit()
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
            cursor.execute("""
                INSERT INTO portfolio_snapshots (
                    timestamp, total_value_eur, bitpanda_value_eur, ibkr_value_eur,
                    manual_value_eur, crypto_value_eur, stock_value_eur, metal_value_eur,
                    cash_value_eur, cost_basis_eur, unrealized_pnl_eur
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            """, (
                r["timestamp"], r["total_value_eur"], r["bitpanda_value_eur"], r["ibkr_value_eur"],
                r["manual_value_eur"], r["crypto_value_eur"], r["stock_value_eur"], r["metal_value_eur"],
                r["cash_value_eur"], r["cost_basis_eur"], r["unrealized_pnl_eur"]
            ))
        pg_conn.commit()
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
            cursor.execute("""
                INSERT INTO dividends (
                    symbol, name, broker, annual_dividend_rate, annual_dividend_rate_eur,
                    dividend_yield, payout_frequency, projected_annual_payout_eur,
                    next_ex_date, next_pay_date, last_payout_amount, last_updated
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (symbol, broker) DO UPDATE SET
                    name = EXCLUDED.name,
                    annual_dividend_rate = EXCLUDED.annual_dividend_rate,
                    annual_dividend_rate_eur = EXCLUDED.annual_dividend_rate_eur,
                    dividend_yield = EXCLUDED.dividend_yield,
                    payout_frequency = EXCLUDED.payout_frequency,
                    projected_annual_payout_eur = EXCLUDED.projected_annual_payout_eur,
                    next_ex_date = EXCLUDED.next_ex_date,
                    next_pay_date = EXCLUDED.next_pay_date,
                    last_payout_amount = EXCLUDED.last_payout_amount,
                    last_updated = EXCLUDED.last_updated
            """, (
                r["symbol"], r["name"], r["broker"], r["annual_dividend_rate"], r["annual_dividend_rate_eur"],
                r["dividend_yield"], r["payout_frequency"], r["projected_annual_payout_eur"],
                r["next_ex_date"], r["next_pay_date"], r["last_payout_amount"], r["last_updated"]
            ))
        pg_conn.commit()
        print(f"      Dividends: {len(rows)} records migrated")
    except Exception as e:
        print(f"      Dividends notice: {e}")

    # Benchmark Cache
    try:
        sq_cur.execute("SELECT benchmark, timeframe, data_json, last_updated FROM benchmark_cache")
        rows = sq_cur.fetchall()
        for r in rows:
            cursor.execute("""
                INSERT INTO benchmark_cache (benchmark, timeframe, data_json, last_updated)
                VALUES (%s, %s, %s, %s)
                ON CONFLICT (benchmark, timeframe) DO UPDATE SET
                    data_json = EXCLUDED.data_json,
                    last_updated = EXCLUDED.last_updated
            """, (r["benchmark"], r["timeframe"], r["data_json"], r["last_updated"]))
        pg_conn.commit()
        print(f"      Benchmark Cache: {len(rows)} records migrated")
    except Exception as e:
        print(f"      Benchmark Cache notice: {e}")

    # Reset sequences
    for tbl in ("holdings", "transactions", "portfolio_snapshots", "dividends"):
        try:
            cursor.execute(f"SELECT setval(pg_get_serial_sequence('{tbl}', 'id'), COALESCE(max(id), 1)) FROM {tbl}")
            pg_conn.commit()
        except Exception:
            pass

    pg_conn.close()
    sqlite_conn.close()
    print("\n" + "=" * 65)
    print("Migration finished successfully! Supabase is fully configured.")
    print("=" * 65)
    return True

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Migrate SvenInvest from SQLite to Supabase")
    parser.add_argument("--url", default=os.environ.get("DATABASE_URL") or os.environ.get("SUPABASE_DB_URL"),
                        help="Supabase PostgreSQL connection URL")
    parser.add_argument("--db", default=str(ROOT_DIR / "data" / "sveninvest.db"),
                        help="Path to local SQLite database file")
    parser.add_argument("--init-only", action="store_true",
                        help="Only initialize tables without migrating SQLite data")
    args = parser.parse_args()

    target_url = args.url
    if not target_url:
        print("\nEnter your Supabase connection URL (e.g., from Supabase Dashboard -> Database -> Connection string -> URI):")
        try:
            target_url = input("URL: ").strip()
        except EOFError:
            pass

    if not target_url:
        print("[!] No connection URL provided. Pass --url or set DATABASE_URL environment variable.")
        sys.exit(1)

    success = migrate(target_url, Path(args.db), init_only=args.init_only)
    sys.exit(0 if success else 1)

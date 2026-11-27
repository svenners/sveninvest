import sqlite3
import json
import os
import ssl
import logging
import urllib.parse
from contextlib import contextmanager
from datetime import datetime
from app.config import DB_PATH, DATABASE_URL, TURSO_DATABASE_URL, TURSO_AUTH_TOKEN

logger = logging.getLogger("sveninvest.database")

def _parse_pg_url(url: str) -> dict:
    """Parse PostgreSQL connection URL into pg8000.dbapi arguments."""
    p = urllib.parse.urlparse(url)
    user = urllib.parse.unquote(p.username or "postgres")
    password = urllib.parse.unquote(p.password or "")
    host = p.hostname or "localhost"
    port = p.port or 5432
    db = p.path.lstrip("/") or "postgres"
    
    # Supabase, Neon, pooled and cloud connections require SSL
    needs_ssl = (
        "sslmode" in p.query
        or "supabase" in host
        or "neon.tech" in host
        or "aivencloud" in host
        or "pooler" in host
        or port == 6543
    )
    ssl_context = ssl.create_default_context() if needs_ssl else None

    return {
        "user": user,
        "password": password,
        "host": host,
        "port": port,
        "database": db,
        "ssl_context": ssl_context
    }

class Row:
    """Dict-like and tuple-like row object matching sqlite3.Row behavior across SQLite, Postgres, and Turso."""
    def __init__(self, description, values):
        self._values = tuple(values) if values is not None else ()
        self._keys = [col[0].lower() for col in description] if description else []
        self._map = {k: v for k, v in zip(self._keys, self._values)}

    def __getitem__(self, item):
        if isinstance(item, int):
            return self._values[item]
        return self._map[str(item).lower()]

    def keys(self):
        return self._keys

    def values(self):
        return self._values

    def items(self):
        return self._map.items()

    def get(self, key, default=None):
        return self._map.get(str(key).lower(), default)

    def __iter__(self):
        return iter(self._values)

    def __len__(self):
        return len(self._values)

    def __contains__(self, item):
        if isinstance(item, str):
            return item.lower() in self._map
        return item in self._values

    def __repr__(self):
        return f"<Row {self._map}>"

# ---------------------------------------------------------
# PostgreSQL / Supabase / Neon Support
# ---------------------------------------------------------

class PostgresCursorWrapper:
    """Cursor wrapper that translates '?' placeholders to '%s' and wraps output in Row."""
    def __init__(self, cursor):
        self._cursor = cursor

    @property
    def description(self):
        return self._cursor.description

    @property
    def rowcount(self):
        return self._cursor.rowcount

    def _convert_sql(self, sql: str) -> str:
        return sql.replace("?", "%s")

    def execute(self, sql, params=None):
        conv_sql = self._convert_sql(sql)
        if params is not None:
            if isinstance(params, (list, tuple)):
                self._cursor.execute(conv_sql, params)
            elif isinstance(params, dict):
                self._cursor.execute(conv_sql, params)
            else:
                self._cursor.execute(conv_sql, (params,))
        else:
            self._cursor.execute(conv_sql)
        return self

    def executemany(self, sql, params_seq):
        conv_sql = self._convert_sql(sql)
        self._cursor.executemany(conv_sql, params_seq)
        return self

    def fetchone(self):
        row = self._cursor.fetchone()
        if row is None:
            return None
        return Row(self._cursor.description, row)

    def fetchall(self):
        rows = self._cursor.fetchall()
        if not rows:
            return []
        desc = self._cursor.description
        return [Row(desc, r) for r in rows]

    def fetchmany(self, size=None):
        rows = self._cursor.fetchmany(size) if size is not None else self._cursor.fetchmany()
        if not rows:
            return []
        desc = self._cursor.description
        return [Row(desc, r) for r in rows]

    def close(self):
        self._cursor.close()

class PostgresConnectionWrapper:
    """Connection wrapper for pg8000 DB-API."""
    def __init__(self, conn):
        self._conn = conn

    def cursor(self):
        return PostgresCursorWrapper(self._conn.cursor())

    def commit(self):
        self._conn.commit()

    def rollback(self):
        self._conn.rollback()

    def close(self):
        self._conn.close()

# ---------------------------------------------------------
# Turso / LibSQL Cloud SQLite Support
# ---------------------------------------------------------

class LibsqlCursorWrapper:
    """Cursor wrapper for Turso / LibSQL client."""
    def __init__(self, client):
        self._client = client
        self._result = None
        self._row_idx = 0

    @property
    def description(self):
        if not self._result or not self._result.columns:
            return None
        return [(c, None, None, None, None, None, None) for c in self._result.columns]

    @property
    def rowcount(self):
        return self._result.rows_affected if self._result else -1

    def execute(self, sql, params=None):
        if params is None:
            args = []
        elif isinstance(params, (list, tuple)):
            args = list(params)
        elif isinstance(params, dict):
            args = params
        else:
            args = [params]
        self._result = self._client.execute(sql, args)
        self._row_idx = 0
        return self

    def executemany(self, sql, params_seq):
        for p in params_seq:
            self.execute(sql, p)
        return self

    def fetchone(self):
        if not self._result or self._row_idx >= len(self._result.rows):
            return None
        raw = self._result.rows[self._row_idx]
        self._row_idx += 1
        return Row(self.description, raw)

    def fetchall(self):
        if not self._result:
            return []
        desc = self.description
        rows = [Row(desc, r) for r in self._result.rows[self._row_idx:]]
        self._row_idx = len(self._result.rows)
        return rows

    def fetchmany(self, size=None):
        if not self._result or self._row_idx >= len(self._result.rows):
            return []
        n = size if size is not None else 1
        desc = self.description
        rows = [Row(desc, r) for r in self._result.rows[self._row_idx:self._row_idx + n]]
        self._row_idx += len(rows)
        return rows

    def close(self):
        pass

class LibsqlConnectionWrapper:
    """Connection wrapper for Turso / LibSQL client."""
    def __init__(self, client):
        self._client = client

    def cursor(self):
        return LibsqlCursorWrapper(self._client)

    def commit(self):
        pass

    def rollback(self):
        pass

    def close(self):
        self._client.close()

# ---------------------------------------------------------
# Engine Detection & Connection Management
# ---------------------------------------------------------

def is_turso_active() -> bool:
    """Check if Turso / LibSQL is configured and not in test mode."""
    return bool(TURSO_DATABASE_URL and os.environ.get("TESTING") != "1")

def is_postgres_active() -> bool:
    """Check if PostgreSQL (Neon / Supabase) is configured and not in test mode."""
    return bool(
        DATABASE_URL
        and not is_turso_active()
        and (DATABASE_URL.startswith("postgres://") or DATABASE_URL.startswith("postgresql://"))
        and os.environ.get("TESTING") != "1"
    )

@contextmanager
def get_db():
    """Context manager yielding a database connection (Turso, PostgreSQL, or SQLite)."""
    if is_turso_active():
        import libsql_client
        url = TURSO_DATABASE_URL
        if url.startswith("libsql://"):
            url = "https://" + url[len("libsql://"):]
        client = libsql_client.create_client_sync(url=url, auth_token=TURSO_AUTH_TOKEN)
        wrapped = LibsqlConnectionWrapper(client)
        try:
            yield wrapped
        finally:
            wrapped.close()
    elif is_postgres_active():
        import pg8000.dbapi
        kwargs = _parse_pg_url(DATABASE_URL)
        conn = pg8000.dbapi.connect(**kwargs)
        wrapped = PostgresConnectionWrapper(conn)
        try:
            yield wrapped
        finally:
            wrapped.close()
    else:
        conn = sqlite3.connect(DB_PATH)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
        finally:
            conn.close()

def init_db():
    """Initialize database schemas for Turso, PostgreSQL, or SQLite."""
    with get_db() as conn:
        cursor = conn.cursor()
        
        if is_postgres_active():
            logger.info("Initializing PostgreSQL database schemas...")
            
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
            
        else:
            # SQLite and Turso / LibSQL schemas
            logger.info("Initializing SQLite / Turso database schemas...")
            
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS settings (
                    key TEXT PRIMARY KEY,
                    value TEXT,
                    updated_at TEXT
                )
            """)
            
            cursor.execute("""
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
            
            cursor.execute("""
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
            
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS fx_rates (
                    pair TEXT PRIMARY KEY,
                    rate REAL NOT NULL,
                    last_updated TEXT NOT NULL
                )
            """)
            
            cursor.execute("""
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
            
            cursor.execute("PRAGMA table_info(portfolio_snapshots)")
            existing_cols = [row[1] for row in cursor.fetchall()]
            if "cost_basis_eur" not in existing_cols:
                cursor.execute("ALTER TABLE portfolio_snapshots ADD COLUMN cost_basis_eur REAL NOT NULL DEFAULT 0")
            if "unrealized_pnl_eur" not in existing_cols:
                cursor.execute("ALTER TABLE portfolio_snapshots ADD COLUMN unrealized_pnl_eur REAL NOT NULL DEFAULT 0")
            
            cursor.execute("""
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
            
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS benchmark_cache (
                    benchmark TEXT NOT NULL,
                    timeframe TEXT NOT NULL,
                    data_json TEXT NOT NULL,
                    last_updated TEXT NOT NULL,
                    PRIMARY KEY(benchmark, timeframe)
                )
            """)
            
        conn.commit()

def get_setting(key: str, default=None):
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT value FROM settings WHERE key = ?", (key,))
        row = cursor.fetchone()
        return row["value"] if row else default

def set_setting(key: str, value: str):
    with get_db() as conn:
        cursor = conn.cursor()
        now = datetime.now().isoformat()
        cursor.execute("""
            INSERT INTO settings (key, value, updated_at)
            VALUES (?, ?, ?)
            ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at
        """, (key, value, now))
        conn.commit()

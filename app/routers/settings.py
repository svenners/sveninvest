from fastapi import APIRouter
from datetime import datetime
from app.database import get_db, get_setting, set_setting
from app.models import SettingsUpdate
from app.config import DEFAULT_BASE_CURRENCY, SUPPORTED_CURRENCIES

router = APIRouter(prefix="/api/settings", tags=["settings"])

@router.get("")
async def get_settings():
    return {
        "base_currency": get_setting("base_currency", DEFAULT_BASE_CURRENCY),
        "supported_currencies": SUPPORTED_CURRENCIES,
        "auto_refresh_minutes": int(get_setting("auto_refresh_minutes", 15)),
        "theme": get_setting("theme", "dark")
    }

@router.post("")
async def update_settings(data: SettingsUpdate):
    if data.base_currency:
        set_setting("base_currency", data.base_currency.upper())
    if data.auto_refresh_minutes:
        set_setting("auto_refresh_minutes", str(data.auto_refresh_minutes))
    return {"success": True, "message": "Settings updated."}

from app.services.scheduler import get_auto_sync_info, run_auto_sync_job
from pydantic import BaseModel

class AutoSyncUpdate(BaseModel):
    enabled: bool
    interval_hours: int = 6

@router.get("/auto-sync")
async def get_auto_sync_status():
    """Retrieve auto-sync scheduler state, interval, and next execution time."""
    return get_auto_sync_info()

@router.post("/auto-sync")
async def set_auto_sync_status(body: AutoSyncUpdate):
    """Enable/disable auto-sync and set interval frequency (1, 2, 4, 6, 12, 24 hours)."""
    set_setting("auto_sync_enabled", "true" if body.enabled else "false")
    set_setting("auto_sync_interval_hours", str(max(1, body.interval_hours)))
    return {
        "success": True,
        "message": f"Auto-sync {'enabled' if body.enabled else 'disabled'} (Interval: every {body.interval_hours} hours).",
        "data": get_auto_sync_info()
    }

@router.post("/auto-sync/trigger")
async def trigger_auto_sync():
    """Manually trigger an immediate full sync across all configured brokers, FX rates, and snapshot."""
    res = await run_auto_sync_job()
    return res


@router.post("/demo-data")
async def load_demo_data():
    """Populate sample realistic Bitpanda and IBKR portfolio data for instant demonstration."""
    now = datetime.now().isoformat()
    
    sample_holdings = [
        # Bitpanda Holdings (Crypto, Metals, Cash)
        {
            "broker": "bitpanda",
            "account_id": "bp_btc_01",
            "symbol": "BTC",
            "name": "Bitcoin",
            "asset_class": "crypto",
            "quantity": 0.425,
            "currency": "EUR",
            "cost_basis": 24000.0,
            "cost_basis_eur": 24000.0,
            "current_price": 64500.0,
            "current_price_eur": 64500.0,
            "current_value": 27412.50,
            "current_value_eur": 27412.50,
            "unrealized_pnl_eur": 3412.50,
            "unrealized_pnl_percent": 14.22,
            "last_updated": now
        },
        {
            "broker": "bitpanda",
            "account_id": "bp_eth_01",
            "symbol": "ETH",
            "name": "Ethereum",
            "asset_class": "crypto",
            "quantity": 3.85,
            "currency": "EUR",
            "cost_basis": 9800.0,
            "cost_basis_eur": 9800.0,
            "current_price": 3150.0,
            "current_price_eur": 3150.0,
            "current_value": 12127.50,
            "current_value_eur": 12127.50,
            "unrealized_pnl_eur": 2327.50,
            "unrealized_pnl_percent": 23.75,
            "last_updated": now
        },
        {
            "broker": "bitpanda",
            "account_id": "bp_gold_01",
            "symbol": "XAU",
            "name": "Gold Physical",
            "asset_class": "commodity",
            "quantity": 50.0, # grams
            "currency": "EUR",
            "cost_basis": 3200.0,
            "cost_basis_eur": 3200.0,
            "current_price": 74.20,
            "current_price_eur": 74.20,
            "current_value": 3710.00,
            "current_value_eur": 3710.00,
            "unrealized_pnl_eur": 510.00,
            "unrealized_pnl_percent": 15.94,
            "last_updated": now
        },
        {
            "broker": "bitpanda",
            "account_id": "bp_fiat_eur",
            "symbol": "EUR",
            "name": "Bitpanda EUR Cash",
            "asset_class": "cash",
            "quantity": 1450.00,
            "currency": "EUR",
            "cost_basis": 1450.00,
            "cost_basis_eur": 1450.00,
            "current_price": 1.0,
            "current_price_eur": 1.0,
            "current_value": 1450.00,
            "current_value_eur": 1450.00,
            "unrealized_pnl_eur": 0.0,
            "unrealized_pnl_percent": 0.0,
            "last_updated": now
        },
        
        # Interactive Brokers Holdings (Stocks, ETFs, Cash USD)
        {
            "broker": "ibkr",
            "account_id": "U1234567",
            "symbol": "VWCE",
            "name": "Vanguard FTSE All-World UCITS ETF",
            "asset_class": "etf",
            "quantity": 250,
            "currency": "EUR",
            "cost_basis": 26500.0,
            "cost_basis_eur": 26500.0,
            "current_price": 128.40,
            "current_price_eur": 128.40,
            "current_value": 32100.00,
            "current_value_eur": 32100.00,
            "unrealized_pnl_eur": 5600.00,
            "unrealized_pnl_percent": 21.13,
            "last_updated": now
        },
        {
            "broker": "ibkr",
            "account_id": "U1234567",
            "symbol": "AAPL",
            "name": "Apple Inc.",
            "asset_class": "stock",
            "quantity": 80,
            "currency": "USD",
            "cost_basis": 14400.0,
            "cost_basis_eur": 13248.0,
            "current_price": 224.50,
            "current_price_eur": 206.54,
            "current_value": 17960.00,
            "current_value_eur": 16523.20,
            "unrealized_pnl_eur": 3275.20,
            "unrealized_pnl_percent": 24.72,
            "last_updated": now
        },
        {
            "broker": "ibkr",
            "account_id": "U1234567",
            "symbol": "MSFT",
            "name": "Microsoft Corporation",
            "asset_class": "stock",
            "quantity": 35,
            "currency": "USD",
            "cost_basis": 12600.0,
            "cost_basis_eur": 11592.0,
            "current_price": 435.00,
            "current_price_eur": 400.20,
            "current_value": 15225.00,
            "current_value_eur": 14007.00,
            "unrealized_pnl_eur": 2415.00,
            "unrealized_pnl_percent": 20.83,
            "last_updated": now
        },
        {
            "broker": "ibkr",
            "account_id": "U1234567",
            "symbol": "CASH_USD",
            "name": "IBKR Cash (USD)",
            "asset_class": "cash",
            "quantity": 4200.00,
            "currency": "USD",
            "cost_basis": 4200.00,
            "cost_basis_eur": 3864.00,
            "current_price": 1.0,
            "current_price_eur": 0.92,
            "current_value": 4200.00,
            "current_value_eur": 3864.00,
            "unrealized_pnl_eur": 0.0,
            "unrealized_pnl_percent": 0.0,
            "last_updated": now
        }
    ]

    sample_transactions = [
        ("demo_tx_1", "bitpanda", "2024-01-10T10:15:00", "BUY", "BTC", "Bitcoin", "crypto", 0.25, 42000.0, "EUR", 10500.0, 15.0, "EUR", 0.0, "Bitpanda Mobile App"),
        ("demo_tx_2", "bitpanda", "2024-02-14T14:30:00", "BUY", "ETH", "Ethereum", "crypto", 2.0, 2800.0, "EUR", 5600.0, 8.0, "EUR", 0.0, "Bitpanda Savings Plan"),
        ("demo_tx_3", "ibkr", "2024-03-01T15:45:00", "BUY", "VWCE", "Vanguard FTSE All-World", "etf", 100, 112.50, "EUR", 11250.0, 1.25, "EUR", 0.0, "IBKR Monthly Allocation"),
        ("demo_tx_4", "ibkr", "2024-04-18T16:00:00", "BUY", "AAPL", "Apple Inc.", "stock", 40, 175.00, "USD", 7000.0, 1.00, "USD", 0.0, "IBKR Limit Order"),
        ("demo_tx_5", "ibkr", "2024-06-15T09:00:00", "DIVIDEND", "AAPL", "Apple Inc.", "stock", 80, 0.25, "USD", 20.0, 0.0, "USD", 0.0, "Quarterly Dividend"),
        ("demo_tx_6", "bitpanda", "2024-07-20T11:20:00", "BUY", "XAU", "Gold Physical", "commodity", 25.0, 71.00, "EUR", 1775.0, 2.5, "EUR", 0.0, "Bitpanda Metals")
    ]

    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute("DELETE FROM holdings")
        cursor.execute("DELETE FROM transactions WHERE external_id LIKE 'demo_%'")
        
        for h in sample_holdings:
            cursor.execute("""
                INSERT INTO holdings (
                    broker, account_id, symbol, name, asset_class, quantity, currency,
                    cost_basis, cost_basis_eur, current_price, current_price_eur,
                    current_value, current_value_eur, unrealized_pnl_eur, unrealized_pnl_percent,
                    last_updated
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                h["broker"], h["account_id"], h["symbol"], h["name"], h["asset_class"],
                h["quantity"], h["currency"], h["cost_basis"], h["cost_basis_eur"],
                h["current_price"], h["current_price_eur"], h["current_value"],
                h["current_value_eur"], h["unrealized_pnl_eur"], h["unrealized_pnl_percent"],
                h["last_updated"]
            ))

        for t in sample_transactions:
            cursor.execute("""
                INSERT INTO transactions (
                    external_id, broker, timestamp, type, symbol, name, asset_class,
                    quantity, price, price_currency, total_amount, fee, fee_currency,
                    realized_pnl_eur, notes
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT (external_id) DO NOTHING
            """, t)
            
        conn.commit()

    set_setting("last_bitpanda_sync", now)
    set_setting("last_ibkr_sync", now)

    return {"success": True, "message": "Demo investment portfolio loaded successfully!"}

@router.post("/clear-data")
async def clear_data():
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute("DELETE FROM holdings")
        cursor.execute("DELETE FROM transactions")
        cursor.execute("DELETE FROM portfolio_snapshots")
        conn.commit()
    return {"success": True, "message": "All portfolio data and transactions cleared."}

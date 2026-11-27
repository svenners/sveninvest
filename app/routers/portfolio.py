from fastapi import APIRouter, HTTPException, Query
from typing import Optional
from datetime import datetime
from app.services.portfolio import (
    get_portfolio_summary,
    get_holdings_list,
    get_charts_data
)
from app.models import ManualHoldingCreate
from app.database import get_db
from app.services.market_data import update_fx_rates, convert_to_eur

router = APIRouter(prefix="/api/portfolio", tags=["portfolio"])

@router.get("/summary")
async def summary():
    return get_portfolio_summary()

@router.get("/holdings")
async def holdings(
    broker: Optional[str] = Query(None, description="Filter by broker (all, bitpanda, ibkr, manual)"),
    asset_class: Optional[str] = Query(None, description="Filter by asset class (all, crypto, stock, etf, commodity, cash)")
):
    return get_holdings_list(broker=broker, asset_class=asset_class)

@router.get("/charts")
async def charts():
    return get_charts_data()

@router.post("/manual")
async def add_manual_holding(item: ManualHoldingCreate):
    fx_rates = await update_fx_rates()
    val = round(item.quantity * item.current_price, 2)
    val_eur = convert_to_eur(val, item.currency, fx_rates)
    cost_eur = convert_to_eur(item.cost_basis, item.currency, fx_rates)
    price_eur = convert_to_eur(item.current_price, item.currency, fx_rates)
    pnl_eur = round(val_eur - cost_eur, 2)
    pnl_pct = round((pnl_eur / cost_eur) * 100, 2) if cost_eur > 0 else 0.0
    now = datetime.now().isoformat()

    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute("""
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
            "manual", "MANUAL", item.symbol.upper(), item.name, item.asset_class.lower(),
            item.quantity, item.currency.upper(), item.cost_basis, cost_eur,
            item.current_price, price_eur, val, val_eur, pnl_eur, pnl_pct, now
        ))
        conn.commit()

    return {"success": True, "message": f"Asset {item.symbol.upper()} saved successfully."}

@router.delete("/holdings/{holding_id}")
async def delete_holding(holding_id: int):
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute("DELETE FROM holdings WHERE id = ?", (holding_id,))
        if cursor.rowcount == 0:
            raise HTTPException(status_code=404, detail="Holding not found")
        conn.commit()
    return {"success": True, "message": "Holding deleted"}

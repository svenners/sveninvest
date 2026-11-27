import logging
from datetime import datetime
from app.database import get_db, get_setting

logger = logging.getLogger(__name__)

def take_portfolio_snapshot(force: bool = False, totals: dict = None) -> bool:
    """Record current portfolio net worth, broker split, asset breakdown, and cost basis."""
    now = datetime.now().isoformat()
    today = datetime.now().strftime("%Y-%m-%d")

    try:
        with get_db() as conn:
            c = conn.cursor()
            if not force:
                c.execute("SELECT id FROM portfolio_snapshots WHERE timestamp LIKE ? LIMIT 1", (f"{today}%",))
                if c.fetchone():
                    return False  # Already exists for today

            if not totals:
                # Query holdings directly
                c.execute("SELECT broker, asset_class, quantity, cost_basis_eur, current_value_eur, unrealized_pnl_eur FROM holdings WHERE quantity > 0")
                rows = c.fetchall()
                if not rows:
                    return False
                
                tot_val = sum(float(r["current_value_eur"] or 0) for r in rows)
                tot_cost = sum(float(r["cost_basis_eur"] or 0) for r in rows)
                tot_pnl = sum(float(r["unrealized_pnl_eur"] or 0) for r in rows)
                
                bp_val = sum(float(r["current_value_eur"] or 0) for r in rows if r["broker"] == "bitpanda")
                ibkr_val = sum(float(r["current_value_eur"] or 0) for r in rows if r["broker"] == "ibkr")
                man_val = sum(float(r["current_value_eur"] or 0) for r in rows if r["broker"] not in ("bitpanda", "ibkr"))
                
                crypto_val = sum(float(r["current_value_eur"] or 0) for r in rows if r["asset_class"] == "crypto")
                stock_val = sum(float(r["current_value_eur"] or 0) for r in rows if r["asset_class"] in ("stock", "etf"))
                metal_val = sum(float(r["current_value_eur"] or 0) for r in rows if r["asset_class"] == "commodity")
                cash_val = sum(float(r["current_value_eur"] or 0) for r in rows if r["asset_class"] == "cash")
            else:
                tot_val = totals.get("total_net_worth", 0.0)
                tot_cost = totals.get("total_cost_basis", 0.0)
                tot_pnl = totals.get("total_unrealized_pnl", 0.0)
                bp_val = totals.get("bitpanda", 0.0)
                ibkr_val = totals.get("ibkr", 0.0)
                man_val = totals.get("manual", 0.0)
                crypto_val = totals.get("crypto", 0.0)
                stock_val = totals.get("stock", 0.0)
                metal_val = totals.get("commodity", 0.0)
                cash_val = totals.get("cash", 0.0)

            if tot_val <= 0:
                return False

            c.execute("""
                INSERT INTO portfolio_snapshots (
                    timestamp, total_value_eur, bitpanda_value_eur, ibkr_value_eur,
                    manual_value_eur, crypto_value_eur, stock_value_eur,
                    metal_value_eur, cash_value_eur, cost_basis_eur, unrealized_pnl_eur
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                now, round(tot_val, 2), round(bp_val, 2), round(ibkr_val, 2),
                round(man_val, 2), round(crypto_val, 2), round(stock_val, 2),
                round(metal_val, 2), round(cash_val, 2), round(tot_cost, 2),
                round(tot_pnl, 2)
            ))
            conn.commit()
            logger.info(f"Recorded portfolio snapshot: Net Worth €{tot_val:.2f}")
            return True
    except Exception as e:
        logger.error(f"Error recording portfolio snapshot: {e}")
        return False

def get_portfolio_summary() -> dict:

    """Calculate consolidated net worth, broker breakdowns, asset class totals, and P&L."""
    with get_db() as conn:
        cursor = conn.cursor()
        
        # All holdings
        cursor.execute("""
            SELECT broker, asset_class, quantity, cost_basis_eur, current_value_eur,
                   unrealized_pnl_eur
            FROM holdings
        """)
        rows = cursor.fetchall()
        
        # Realized P&L from transactions
        cursor.execute("SELECT SUM(realized_pnl_eur) as total_realized FROM transactions")
        realized_row = cursor.fetchone()
        total_realized_eur = round(float(realized_row["total_realized"] or 0), 2)
        
        # Status
        bp_key = get_setting("bitpanda_api_key")
        ibkr_token = get_setting("ibkr_flex_token")
        last_bp_sync = get_setting("last_bitpanda_sync")
        last_ibkr_sync = get_setting("last_ibkr_sync")

    total_net_worth = 0.0
    total_cost_basis = 0.0
    total_unrealized_pnl = 0.0
    
    broker_totals = {"bitpanda": 0.0, "ibkr": 0.0, "manual": 0.0}
    asset_totals = {
        "crypto": 0.0,
        "stock": 0.0,
        "etf": 0.0,
        "commodity": 0.0,
        "cash": 0.0,
        "other": 0.0
    }
    
    for r in rows:
        val = float(r["current_value_eur"] or 0)
        cost = float(r["cost_basis_eur"] or 0)
        pnl = float(r["unrealized_pnl_eur"] or 0)
        broker = r["broker"]
        cat = r["asset_class"].lower()
        
        total_net_worth += val
        total_cost_basis += cost
        total_unrealized_pnl += pnl
        
        if broker in broker_totals:
            broker_totals[broker] += val
        else:
            broker_totals["manual"] += val
            
        if cat in asset_totals:
            asset_totals[cat] += val
        elif cat in ("options", "bonds"):
            asset_totals["stock"] += val
        else:
            asset_totals["other"] += val

    unrealized_pct = round((total_unrealized_pnl / total_cost_basis) * 100, 2) if total_cost_basis > 0 else 0.0
    now = datetime.now().isoformat()

    # Record snapshot
    take_portfolio_snapshot(force=False, totals={
        "total_net_worth": total_net_worth,
        "total_cost_basis": total_cost_basis,
        "total_unrealized_pnl": total_unrealized_pnl,
        "bitpanda": broker_totals["bitpanda"],
        "ibkr": broker_totals["ibkr"],
        "manual": broker_totals["manual"],
        "crypto": asset_totals["crypto"],
        "stock": asset_totals["stock"] + asset_totals["etf"],
        "commodity": asset_totals["commodity"],
        "cash": asset_totals["cash"]
    })

    return {
        "total_net_worth_eur": round(total_net_worth, 2),
        "total_cost_basis_eur": round(total_cost_basis, 2),
        "total_unrealized_pnl_eur": round(total_unrealized_pnl, 2),
        "total_unrealized_pnl_percent": unrealized_pct,
        "total_realized_pnl_eur": total_realized_eur,
        
        "bitpanda_total_eur": round(broker_totals["bitpanda"], 2),
        "ibkr_total_eur": round(broker_totals["ibkr"], 2),
        "manual_total_eur": round(broker_totals["manual"], 2),
        
        "crypto_total_eur": round(asset_totals["crypto"], 2),
        "stock_total_eur": round(asset_totals["stock"] + asset_totals["etf"], 2),
        "commodity_total_eur": round(asset_totals["commodity"], 2),
        "cash_total_eur": round(asset_totals["cash"], 2),
        "other_total_eur": round(asset_totals["other"], 2),
        
        "bitpanda_connected": bool(bp_key or broker_totals["bitpanda"] > 0),
        "ibkr_connected": bool(ibkr_token or broker_totals["ibkr"] > 0),
        "last_bitpanda_sync": last_bp_sync,
        "last_ibkr_sync": last_ibkr_sync,
        "last_updated": now
    }

def get_holdings_list(broker: str = None, asset_class: str = None) -> list:
    """Retrieve holdings with percentage of total portfolio calculated."""
    with get_db() as conn:
        cursor = conn.cursor()
        query = "SELECT * FROM holdings WHERE quantity > 0"
        params = []
        if broker and broker != "all":
            query += " AND broker = ?"
            params.append(broker.lower())
        if asset_class and asset_class != "all":
            query += " AND asset_class = ?"
            params.append(asset_class.lower())
            
        query += " ORDER BY current_value_eur DESC"
        cursor.execute(query, params)
        rows = cursor.fetchall()
        
        cursor.execute("SELECT SUM(current_value_eur) as total FROM holdings")
        tot_row = cursor.fetchone()
        portfolio_total = float(tot_row["total"] or 1.0)
        if portfolio_total <= 0:
            portfolio_total = 1.0

        result = []
        for r in rows:
            val_eur = float(r["current_value_eur"] or 0)
            share_pct = round((val_eur / portfolio_total) * 100, 2)
            result.append({
                "id": r["id"],
                "broker": r["broker"],
                "account_id": r["account_id"],
                "symbol": r["symbol"],
                "name": r["name"],
                "asset_class": r["asset_class"],
                "quantity": float(r["quantity"] or 0),
                "currency": r["currency"],
                "cost_basis": float(r["cost_basis"] or 0),
                "cost_basis_eur": float(r["cost_basis_eur"] or 0),
                "current_price": float(r["current_price"] or 0),
                "current_price_eur": float(r["current_price_eur"] or 0),
                "current_value": float(r["current_value"] or 0),
                "current_value_eur": val_eur,
                "unrealized_pnl_eur": float(r["unrealized_pnl_eur"] or 0),
                "unrealized_pnl_percent": float(r["unrealized_pnl_percent"] or 0),
                "portfolio_percentage": share_pct,
                "last_updated": r["last_updated"]
            })
        return result

def get_charts_data() -> dict:
    """Return chart-ready datasets for Chart.js."""
    summary = get_portfolio_summary()
    holdings = get_holdings_list()
    
    # 1. Asset allocation
    asset_labels = ["Crypto", "Stocks & ETFs", "Commodities / Metals", "Cash", "Other"]
    asset_values = [
        summary["crypto_total_eur"],
        summary["stock_total_eur"],
        summary["commodity_total_eur"],
        summary["cash_total_eur"],
        summary["other_total_eur"]
    ]
    
    # 2. Broker allocation
    broker_labels = ["Bitpanda", "Interactive Brokers", "Manual / Offline"]
    broker_values = [
        summary["bitpanda_total_eur"],
        summary["ibkr_total_eur"],
        summary["manual_total_eur"]
    ]
    
    # 3. Top Holdings (Top 7 + Others)
    top_labels = []
    top_values = []
    other_val = 0.0
    for idx, h in enumerate(holdings):
        if idx < 7:
            top_labels.append(h["symbol"])
            top_values.append(h["current_value_eur"])
        else:
            other_val += h["current_value_eur"]
            
    if other_val > 0:
        top_labels.append("Other Assets")
        top_values.append(round(other_val, 2))
        
    return {
        "asset_allocation": {
            "labels": asset_labels,
            "values": asset_values
        },
        "broker_allocation": {
            "labels": broker_labels,
            "values": broker_values
        },
        "top_holdings": {
            "labels": top_labels,
            "values": top_values
        }
    }

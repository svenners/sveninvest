import asyncio
import logging
from datetime import datetime, timedelta
import httpx
from app.database import get_db, get_setting
from app.services.market_data import update_fx_rates, convert_to_eur

logger = logging.getLogger(__name__)

# Yahoo Finance ticker mapping for non-US European symbols
YF_SYMBOL_OVERRIDES = {
    "SWEDA": "SWED-A.ST",
    "MAKSY": "MKS.L",
    "BMO": "BMO.TO",
    "RY": "RY.TO",
    "6TVM": "6TVM.DE",
    "EUNL": "EUNL.DE",
    "SXRY": "SXRY.DE",
    "SC0K": "SC0K.DE",
    "VGEK": "VGEK.DE",
    "XESD": "XESD.DE",
    "ASRS": "ASRS.PA",
    "VWCE": "VWCE.DE"
}

# Standard known dividend yields/rates fallback if Yahoo chart events are unavailable
KNOWN_DIVIDENDS_FALLBACK = {
    "BMO": {"rate": 6.20, "curr": "CAD", "freq": "Quarterly", "yield": 4.6},
    "RY": {"rate": 5.84, "curr": "CAD", "freq": "Quarterly", "yield": 3.7},
    "SWEDA": {"rate": 18.50, "curr": "SEK", "freq": "Annual", "yield": 7.8},
    "GOOGL": {"rate": 0.84, "curr": "USD", "freq": "Quarterly", "yield": 0.5},
    "AAPL": {"rate": 1.04, "curr": "USD", "freq": "Quarterly", "yield": 0.5},
    "MSFT": {"rate": 3.40, "curr": "USD", "freq": "Quarterly", "yield": 0.7},
    "MAKSY": {"rate": 0.12, "curr": "GBP", "freq": "Semi-Annual", "yield": 3.2}
}

async def fetch_dividend_metadata(symbol: str, client: httpx.AsyncClient) -> dict:
    """Fetch dividend yield and annual dividend rate for a given symbol."""
    clean_sym = symbol.strip().upper()
    yf_sym = YF_SYMBOL_OVERRIDES.get(clean_sym, clean_sym)
    
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
    
    try:
        url = f"https://query1.finance.yahoo.com/v8/finance/chart/{yf_sym}?range=1y&interval=1mo&events=div"
        resp = await client.get(url, headers=headers)
        if resp.status_code == 200:
            data = resp.json()
            result = data.get("chart", {}).get("result", [{}])[0]
            meta = result.get("meta", {})
            curr = (meta.get("currency") or "EUR").upper()
            price = float(meta.get("regularMarketPrice") or 0)
            
            events = result.get("events", {})
            divs_dict = events.get("dividends", {})
            div_list = sorted(divs_dict.values(), key=lambda x: x.get("date", 0))
            
            if div_list:
                num_divs = len(div_list)
                if num_divs >= 4:
                    annual_rate = sum(d.get("amount", 0) for d in div_list[-4:])
                    freq = "Quarterly"
                    interval_days = 91
                elif num_divs == 2:
                    annual_rate = sum(d.get("amount", 0) for d in div_list[-2:])
                    freq = "Semi-Annual"
                    interval_days = 182
                elif num_divs == 1:
                    annual_rate = div_list[-1].get("amount", 0)
                    freq = "Annual"
                    interval_days = 365
                else:
                    annual_rate = sum(d.get("amount", 0) for d in div_list)
                    freq = "Quarterly"
                    interval_days = 91
                
                div_yield = round((annual_rate / price) * 100, 2) if price > 0 else 0.0
                last_div = div_list[-1]
                last_amount = float(last_div.get("amount", 0))
                last_dt = datetime.fromtimestamp(last_div.get("date", 0))
                
                # Project next ex and pay dates based on frequency
                next_date = last_dt
                while next_date < datetime.now():
                    next_date += timedelta(days=interval_days)
                    
                next_pay = next_date + timedelta(days=14)
                
                return {
                    "annual_dividend_rate": round(annual_rate, 4),
                    "currency": curr,
                    "dividend_yield": div_yield,
                    "frequency": freq,
                    "last_payout_amount": last_amount,
                    "next_ex_date": next_date.strftime("%Y-%m-%d"),
                    "next_pay_date": next_pay.strftime("%Y-%m-%d")
                }
    except Exception as e:
        logger.debug(f"Yahoo dividend fetch for {clean_sym} notice: {e}")

    # Fallback to curated dictionary if available
    if clean_sym in KNOWN_DIVIDENDS_FALLBACK:
        kb = KNOWN_DIVIDENDS_FALLBACK[clean_sym]
        now = datetime.now()
        next_dt = now + timedelta(days=45)
        return {
            "annual_dividend_rate": kb["rate"],
            "currency": kb["curr"],
            "dividend_yield": kb["yield"],
            "frequency": kb["freq"],
            "last_payout_amount": round(kb["rate"] / 4, 4),
            "next_ex_date": next_dt.strftime("%Y-%m-%d"),
            "next_pay_date": (next_dt + timedelta(days=14)).strftime("%Y-%m-%d")
        }

    return {
        "annual_dividend_rate": 0.0,
        "currency": "EUR",
        "dividend_yield": 0.0,
        "frequency": "None",
        "last_payout_amount": 0.0,
        "next_ex_date": None,
        "next_pay_date": None
    }

async def refresh_portfolio_dividends() -> dict:
    """Fetch dividend data for all stock and ETF holdings and save to DB."""
    fx_rates = await update_fx_rates()
    now = datetime.now().isoformat()
    
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT id, broker, symbol, name, quantity, asset_class, currency, current_price_eur
            FROM holdings
            WHERE asset_class IN ('stock', 'etf') AND quantity > 0
        """)
        holdings = cursor.fetchall()
        
    if not holdings:
        return {"success": True, "count": 0, "message": "No stock or ETF holdings found."}

    updated_count = 0
    async with httpx.AsyncClient(timeout=10.0, follow_redirects=True) as client:
        for h in holdings:
            sym = h["symbol"].upper()
            broker = h["broker"]
            name = h["name"]
            qty = float(h["quantity"] or 0)
            
            meta = await fetch_dividend_metadata(sym, client)
            rate_orig = meta["annual_dividend_rate"]
            orig_curr = meta["currency"]
            rate_eur = convert_to_eur(rate_orig, orig_curr, fx_rates)
            div_yield = meta["dividend_yield"]
            freq = meta["frequency"]
            projected_payout_eur = round(qty * rate_eur, 2)
            
            with get_db() as conn:
                cursor = conn.cursor()
                cursor.execute("""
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
                    sym, name, broker, rate_orig, rate_eur, div_yield, freq,
                    projected_payout_eur, meta["next_ex_date"], meta["next_pay_date"],
                    meta["last_payout_amount"], now
                ))
                conn.commit()
            updated_count += 1
            
    return {"success": True, "count": updated_count, "message": f"Updated dividend data for {updated_count} assets."}

def get_dividend_summary_data() -> dict:
    """Calculate portfolio dividend income, calendar events, and 12-month projections."""
    with get_db() as conn:
        cursor = conn.cursor()
        
        # Get all dividend records matched with current holdings
        cursor.execute("""
            SELECT d.*, h.quantity, h.current_value_eur, h.cost_basis_eur
            FROM dividends d
            JOIN holdings h ON d.symbol = h.symbol AND d.broker = h.broker
            WHERE h.quantity > 0 AND d.projected_annual_payout_eur > 0
            ORDER BY d.projected_annual_payout_eur DESC
        """)
        div_rows = cursor.fetchall()
        
        # Portfolio totals
        cursor.execute("SELECT SUM(current_value_eur) as total_val, SUM(cost_basis_eur) as total_cost FROM holdings")
        totals = cursor.fetchone()
        port_val = float(totals["total_val"] or 1.0)
        port_cost = float(totals["total_cost"] or 1.0)

    total_annual_income = 0.0
    paying_holdings = []
    upcoming_events = []
    
    # 12-Month distribution bucket
    months_labels = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
    monthly_distribution = [0.0] * 12
    
    now = datetime.now()
    
    for r in div_rows:
        sym = r["symbol"]
        payout_eur = float(r["projected_annual_payout_eur"] or 0)
        qty = float(r["quantity"] or 0)
        yield_pct = float(r["dividend_yield"] or 0)
        freq = r["payout_frequency"]
        rate_eur = float(r["annual_dividend_rate_eur"] or 0)
        val_eur = float(r["current_value_eur"] or 0)
        
        total_annual_income += payout_eur
        
        paying_holdings.append({
            "id": r["id"],
            "symbol": sym,
            "name": r["name"],
            "broker": r["broker"],
            "quantity": qty,
            "annual_rate_eur": rate_eur,
            "dividend_yield": yield_pct,
            "projected_annual_payout_eur": payout_eur,
            "frequency": freq,
            "next_ex_date": r["next_ex_date"],
            "next_pay_date": r["next_pay_date"]
        })
        
        # Distribute into the 12 calendar months based on frequency
        if freq == "Quarterly":
            per_payout = round(payout_eur / 4, 2)
            # Standard quarter months (approximate based on next_pay_date if available)
            base_month = (int(r["next_pay_date"].split("-")[1]) - 1) if r["next_pay_date"] else 2
            for q in range(4):
                m_idx = (base_month + (q * 3)) % 12
                monthly_distribution[m_idx] += per_payout
        elif freq == "Semi-Annual":
            per_payout = round(payout_eur / 2, 2)
            base_month = (int(r["next_pay_date"].split("-")[1]) - 1) if r["next_pay_date"] else 4
            for s in range(2):
                m_idx = (base_month + (s * 6)) % 12
                monthly_distribution[m_idx] += per_payout
        elif freq == "Annual":
            base_month = (int(r["next_pay_date"].split("-")[1]) - 1) if r["next_pay_date"] else 3
            monthly_distribution[base_month % 12] += payout_eur
        elif freq == "Monthly":
            per_payout = round(payout_eur / 12, 2)
            for m in range(12):
                monthly_distribution[m] += per_payout

        # Upcoming payment event
        if r["next_pay_date"]:
            upcoming_events.append({
                "symbol": sym,
                "name": r["name"],
                "broker": r["broker"],
                "ex_date": r["next_ex_date"],
                "pay_date": r["next_pay_date"],
                "estimated_amount_eur": round(payout_eur / (4 if freq == 'Quarterly' else (2 if freq == 'Semi-Annual' else 1)), 2),
                "frequency": freq
            })

    # Sort upcoming events by payment date
    upcoming_events.sort(key=lambda x: x["pay_date"] or "")

    monthly_avg = round(total_annual_income / 12, 2)
    portfolio_yield = round((total_annual_income / port_val) * 100, 2) if port_val > 0 else 0.0
    yield_on_cost = round((total_annual_income / port_cost) * 100, 2) if port_cost > 0 else 0.0

    return {
        "summary": {
            "total_annual_income_eur": round(total_annual_income, 2),
            "monthly_average_eur": monthly_avg,
            "portfolio_dividend_yield": portfolio_yield,
            "yield_on_cost": yield_on_cost,
            "paying_positions_count": len(paying_holdings)
        },
        "monthly_forecast": {
            "labels": months_labels,
            "values": [round(v, 2) for v in monthly_distribution]
        },
        "upcoming_events": upcoming_events[:8],
        "holdings": paying_holdings
    }

import logging
import httpx
from datetime import datetime
from app.config import FRANKFURTER_API_URL
from app.database import get_db

logger = logging.getLogger(__name__)

# Fallback FX rates (Currency -> EUR rate, e.g. 1 USD in EUR)
FALLBACK_FX_TO_EUR = {
    "EUR": 1.0,
    "USD": 0.92,
    "GBP": 1.17,
    "CHF": 1.04,
    "CAD": 0.68,
    "AUD": 0.60,
    "JPY": 0.0061,
}

async def update_fx_rates() -> dict:
    """Fetch latest exchange rates from European Central Bank feed and cache in DB."""
    rates_to_eur = {"EUR": 1.0}
    try:
        async with httpx.AsyncClient(timeout=6.0, follow_redirects=True) as client:
            resp = await client.get(f"{FRANKFURTER_API_URL}?from=EUR")
            if resp.status_code == 200:
                data = resp.json()
                fx = data.get("rates", {})
                now = datetime.now().isoformat()
                
                with get_db() as conn:
                    cursor = conn.cursor()
                    cursor.execute("""
                        INSERT INTO fx_rates (pair, rate, last_updated)
                        VALUES ('EUREUR', 1.0, ?)
                        ON CONFLICT (pair) DO UPDATE SET rate = EXCLUDED.rate, last_updated = EXCLUDED.last_updated
                    """, (now,))
                    
                    for curr, rate in fx.items():
                        if rate > 0:
                            eur_rate = 1.0 / rate  # 1 unit of foreign curr in EUR
                            rates_to_eur[curr] = eur_rate
                            cursor.execute("""
                                INSERT INTO fx_rates (pair, rate, last_updated)
                                VALUES (?, ?, ?)
                                ON CONFLICT (pair) DO UPDATE SET rate = EXCLUDED.rate, last_updated = EXCLUDED.last_updated
                            """, (f"{curr}EUR", eur_rate, now))
                    conn.commit()
                logger.info("Successfully refreshed FX rates from ECB")
                return rates_to_eur
    except Exception as e:
        logger.warning(f"Could not refresh live FX rates, using cached or fallback: {e}")

    # Fallback to cached rates in DB
    try:
        with get_db() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT pair, rate FROM fx_rates")
            rows = cursor.fetchall()
            for row in rows:
                pair = row["pair"]
                if pair.endswith("EUR"):
                    curr = pair[:-3]
                    rates_to_eur[curr] = float(row["rate"])
    except Exception:
        pass

    # Merge with default fallbacks
    for curr, r in FALLBACK_FX_TO_EUR.items():
        if curr not in rates_to_eur:
            rates_to_eur[curr] = r

    return rates_to_eur

def convert_to_eur(amount: float, currency: str, fx_rates: dict) -> float:
    """Convert an amount from a given currency to EUR."""
    curr = (currency or "EUR").upper().strip()
    if curr == "EUR" or amount == 0:
        return amount
    rate = fx_rates.get(curr, FALLBACK_FX_TO_EUR.get(curr, 1.0))
    return round(amount * rate, 4)

async def fetch_yahoo_price(symbol: str) -> float | None:
    """Fetch current market price for a stock/ETF ticker via Yahoo Finance."""
    clean_sym = symbol.strip().upper()
    try:
        url = f"https://query1.finance.yahoo.com/v8/finance/chart/{clean_sym}"
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
        }
        async with httpx.AsyncClient(timeout=5.0, headers=headers) as client:
            resp = await client.get(url)
            if resp.status_code == 200:
                data = resp.json()
                meta = data.get("chart", {}).get("result", [{}])[0].get("meta", {})
                price = meta.get("regularMarketPrice")
                if price:
                    return float(price)
    except Exception as e:
        logger.debug(f"Yahoo price fetch failed for {clean_sym}: {e}")
    return None

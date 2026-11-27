import logging
import csv
import io
import httpx
from datetime import datetime
from app.config import BITPANDA_API_URL, BITPANDA_PUBLIC_API_URL, DATA_DIR, BASE_DIR
from app.database import get_db, set_setting, get_setting
from app.services.market_data import convert_to_eur
import json

logger = logging.getLogger(__name__)

BUNDLED_ASSETS_CACHE = BASE_DIR / "data" / "bitpanda_assets_cache.json"
ASSETS_CACHE_FILE = DATA_DIR / "bitpanda_assets_cache.json"

BUNDLED_CURRENCIES_CACHE = BASE_DIR / "data" / "bitpanda_currencies_cache.json"
CURRENCIES_CACHE_FILE = DATA_DIR / "bitpanda_currencies_cache.json"

def resolve_asset_info(aid: str, cid: str, assets_meta: dict, currencies_meta: dict) -> tuple:
    """Resolve asset symbol, full name, and category from Bitpanda metadata."""
    if aid and aid in assets_meta:
        m = assets_meta[aid]
        sym = (m.get("symbol") or "UNKNOWN").upper()
        name = m.get("name") or sym
        grp = (m.get("group") or "").lower()
        typ = (m.get("type") or "").lower()
        cat = "etf" if "etf" in grp or "etf" in name.lower() else ("stock" if "equity" in typ or "stock" in grp else "crypto")
        return sym, name, cat
    if cid and cid in currencies_meta:
        m = currencies_meta[cid]
        sym = (m.get("symbol") or "EUR").upper()
        name = m.get("name") or f"{sym} Cash"
        return sym, name, "cash"
    return "EUR", "EUR Cash", "cash"

async def fetch_bitpanda_assets_metadata(client: httpx.AsyncClient) -> dict:
    """Fetch all tradeable asset metadata (symbol, name, group, type) from Bitpanda Public API with disk cache."""
    # Check runtime cache or bundled repository file first
    cache_path = None
    if ASSETS_CACHE_FILE.exists():
        cache_path = ASSETS_CACHE_FILE
    elif BUNDLED_ASSETS_CACHE.exists():
        cache_path = BUNDLED_ASSETS_CACHE

    if cache_path:
        try:
            with open(cache_path, "r", encoding="utf-8") as f:
                cached = json.load(f)
                if cached and len(cached) > 0:
                    return cached
        except Exception as e:
            logger.debug(f"Failed to read assets cache: {e}")

    assets = {}
    cursor = None
    try:
        while True:
            url = f"{BITPANDA_PUBLIC_API_URL}/assets?pageSize=100"
            if cursor:
                url += f"&cursor={cursor}"
            resp = await client.get(url)
            if resp.status_code != 200:
                break
            data = resp.json()
            for a in data.get("data", []):
                assets[a["id"]] = a
            cursor = data.get("next_cursor")
            if not cursor or not data.get("has_next_page", False):
                break

        # Save to disk cache
        if assets:
            try:
                with open(ASSETS_CACHE_FILE, "w", encoding="utf-8") as f:
                    json.dump(assets, f)
                logger.info(f"Cached {len(assets)} Bitpanda assets to {ASSETS_CACHE_FILE}")
            except OSError:
                pass
    except Exception as e:
        logger.warning(f"Error fetching Bitpanda asset metadata: {e}")
    return assets

async def fetch_bitpanda_currencies_metadata(client: httpx.AsyncClient) -> dict:
    """Fetch fiat currencies metadata from Bitpanda Public API with disk cache."""
    cache_path = None
    if CURRENCIES_CACHE_FILE.exists():
        cache_path = CURRENCIES_CACHE_FILE
    elif BUNDLED_CURRENCIES_CACHE.exists():
        cache_path = BUNDLED_CURRENCIES_CACHE

    if cache_path:
        try:
            with open(cache_path, "r", encoding="utf-8") as f:
                cached = json.load(f)
                if cached:
                    return cached
        except Exception as e:
            logger.debug(f"Failed to read currencies cache: {e}")

    currencies = {}
    try:
        resp = await client.get(f"{BITPANDA_PUBLIC_API_URL}/currencies")
        if resp.status_code == 200:
            for c in resp.json().get("data", []):
                currencies[c["id"]] = c
            try:
                with open(CURRENCIES_CACHE_FILE, "w", encoding="utf-8") as f:
                    json.dump(currencies, f)
            except OSError:
                pass
    except Exception as e:
        logger.warning(f"Error fetching Bitpanda currencies: {e}")
    return currencies

async def test_bitpanda_connection(api_key: str) -> dict:
    """Validate Bitpanda API key by attempting to fetch portfolio."""
    if not api_key:
        return {"success": False, "message": "API key is required"}
    
    clean_key = api_key.strip()
    headers = {
        "x-api-key": clean_key,
        "Accept": "application/json"
    }
    
    try:
        async with httpx.AsyncClient(timeout=10.0, follow_redirects=True) as client:
            # 1. Try modern Public API /v1/portfolio
            resp = await client.get(f"{BITPANDA_PUBLIC_API_URL}/portfolio", headers=headers)
            if resp.status_code == 200:
                data = resp.json().get("data", [])
                return {"success": True, "message": f"Successfully authenticated! Found {len(data)} assets & wallets."}
            elif resp.status_code == 401:
                # 2. Try legacy API with X-API-KEY header as fallback
                legacy_headers = {"X-API-KEY": clean_key, "Accept": "application/json"}
                resp_leg = await client.get(f"{BITPANDA_API_URL}/fiatwallets", headers=legacy_headers)
                if resp_leg.status_code == 200:
                    return {"success": True, "message": "Successfully authenticated via legacy API!"}
                return {"success": False, "message": "Invalid API key (401 Unauthorized). Check your Bitpanda API key."}
            elif resp.status_code == 403:
                return {"success": False, "message": "Forbidden (403). Ensure your API token has 'Balances' permissions enabled."}
            else:
                return {"success": False, "message": f"Bitpanda returned HTTP status {resp.status_code}"}
    except Exception as e:
        return {"success": False, "message": f"Connection error: {str(e)}"}

async def sync_bitpanda(api_key: str, fx_rates: dict) -> dict:
    """Fetch complete portfolio (Stocks, ETFs, Crypto, Commodities, Cash, Earn) and update DB."""
    if not api_key:
        return {"success": False, "message": "No API key configured"}
    
    clean_key = api_key.strip()
    headers = {
        "x-api-key": clean_key,
        "Accept": "application/json"
    }
    
    holdings_to_save = []
    transactions_to_save = []
    now = datetime.now().isoformat()
    
    async with httpx.AsyncClient(timeout=20.0, follow_redirects=True) as client:
        # Step 1: Query Modern Public API /v1/portfolio
        portfolio_resp = await client.get(f"{BITPANDA_PUBLIC_API_URL}/portfolio", headers=headers)
        
        if portfolio_resp.status_code == 200:
            portfolio_items = portfolio_resp.json().get("data", [])
            logger.info(f"Retrieved {len(portfolio_items)} items from Bitpanda Public API")
            
            # Fetch metadata
            assets_meta = await fetch_bitpanda_assets_metadata(client)
            currencies_meta = await fetch_bitpanda_currencies_metadata(client)
            
            for item in portfolio_items:
                aid = item.get("asset_id")
                bal = float(item.get("balance", {}).get("value", 0) or 0)
                if bal <= 0.00000001:
                    continue
                
                # Case A: Asset Holding (Stock, ETF, Crypto, Commodity/Metal)
                if aid and aid in assets_meta:
                    a = assets_meta[aid]
                    grp = (a.get("group") or "").lower()
                    typ = (a.get("type") or "").lower()
                    sym = (a.get("symbol") or "").upper()
                    name = a.get("name") or sym
                    
                    # Classify category
                    if "etf" in grp or "etf" in name.lower():
                        asset_class = "etf"
                    elif "stock" in grp or "equity" in typ:
                        asset_class = "stock"
                    elif "commodity" in typ or "metal" in grp:
                        asset_class = "commodity"
                    elif "crypto" in typ or "token" in grp or "coin" in grp:
                        asset_class = "crypto"
                    else:
                        asset_class = "stock"
                    
                    # Financial valuations provided directly by Bitpanda API
                    curr_val_obj = item.get("currency_balance")
                    current_value_eur = float(curr_val_obj.get("value", 0) or 0) if curr_val_obj else 0.0
                    
                    inv_obj = item.get("invested_amount")
                    cost_basis_eur = float(inv_obj.get("value", 0) or 0) if inv_obj else 0.0
                    
                    pnl_obj = item.get("total_return")
                    unrealized_pnl_eur = float(pnl_obj.get("value", 0) or 0) if pnl_obj else round(current_value_eur - cost_basis_eur, 2)
                    
                    try:
                        pnl_pct = float(item.get("total_return_percent", 0) or 0)
                    except (ValueError, TypeError):
                        pnl_pct = round((unrealized_pnl_eur / cost_basis_eur) * 100, 2) if cost_basis_eur > 0 else 0.0
                    
                    price_eur = round(current_value_eur / bal, 4) if bal > 0 else 0.0
                    
                    holdings_to_save.append({
                        "broker": "bitpanda",
                        "account_id": aid,
                        "symbol": sym,
                        "name": name,
                        "asset_class": asset_class,
                        "quantity": bal,
                        "currency": "EUR",
                        "cost_basis": cost_basis_eur,
                        "cost_basis_eur": cost_basis_eur,
                        "current_price": price_eur,
                        "current_price_eur": price_eur,
                        "current_value": current_value_eur,
                        "current_value_eur": current_value_eur,
                        "unrealized_pnl_eur": unrealized_pnl_eur,
                        "unrealized_pnl_percent": pnl_pct,
                        "last_updated": now
                    })
                
                # Case B: Cash Balances (EUR, GBP, USD, CHF, etc.)
                elif not aid and item.get("balance", {}).get("currency_id") in currencies_meta:
                    cid = item["balance"]["currency_id"]
                    c = currencies_meta[cid]
                    currency_sym = (c.get("symbol") or "EUR").upper()
                    name = c.get("name") or f"{currency_sym} Cash"
                    val_eur = convert_to_eur(bal, currency_sym, fx_rates)
                    
                    holdings_to_save.append({
                        "broker": "bitpanda",
                        "account_id": cid,
                        "symbol": currency_sym,
                        "name": name,
                        "asset_class": "cash",
                        "quantity": bal,
                        "currency": currency_sym,
                        "cost_basis": bal,
                        "cost_basis_eur": val_eur,
                        "current_price": 1.0,
                        "current_price_eur": round(val_eur / bal, 4) if bal else 1.0,
                        "current_value": bal,
                        "current_value_eur": val_eur,
                        "unrealized_pnl_eur": 0.0,
                        "unrealized_pnl_percent": 0.0,
                        "last_updated": now
                    })

            # Fetch Operations (Transactions, Trades, Dividends, Rewards) with cursor pagination
            try:
                all_ops = []
                cursor = None
                while True:
                    url = f"{BITPANDA_PUBLIC_API_URL}/operations?pageSize=100"
                    if cursor:
                        url += f"&cursor={cursor}"
                    ops_resp = await client.get(url, headers=headers)
                    if ops_resp.status_code != 200:
                        break
                    res_json = ops_resp.json()
                    all_ops.extend(res_json.get("data", []))
                    if not res_json.get("has_next_page") or not res_json.get("next_cursor"):
                        break
                    cursor = res_json.get("next_cursor")
                    if len(all_ops) >= 500:
                        break

                for op in all_ops:
                    op_id = op.get("operation_id", "")
                    op_type = op.get("operation_type", "").lower()
                    txs = op.get("transactions", [])

                    # 1. Skip temporary order holds / reserves completely
                    if "reserve" in op_type:
                        continue

                    # 2. Buy operations (stock_exchange_buy, buy, etc.)
                    if "buy" in op_type:
                        asset_tx = next((t for t in txs if t.get("asset_id") and t.get("flow") == "INCOMING"), None)
                        cash_tx = next((t for t in txs if t.get("currency_id") and t.get("flow") == "OUTGOING" and t.get("transaction_type") in ("buy", "transfer")), None)
                        fee_tx = next((t for t in txs if t.get("transaction_type") == "fee"), None)

                        if not asset_tx:
                            asset_tx = next((t for t in txs if t.get("asset_id")), None)

                        if asset_tx:
                            aid = asset_tx.get("asset_id")
                            sym, name, cat = resolve_asset_info(aid, None, assets_meta, currencies_meta)
                            qty = float(asset_tx.get("asset_amount", {}).get("value", 0) or 0)
                            trade = asset_tx.get("trade") or (cash_tx.get("trade") if cash_tx else {}) or {}
                            rate = float(trade.get("rate", 0) or 0)

                            fee = 0.0
                            if fee_tx:
                                fee = float(fee_tx.get("asset_amount", {}).get("value", 0) or 0)
                            elif trade.get("fee"):
                                fee = float(trade["fee"].get("value", 0) or 0)

                            if rate > 0:
                                total = round(qty * rate + fee, 2)
                            else:
                                cash_spent = float(cash_tx.get("asset_amount", {}).get("value", 0) or 0) if cash_tx else 0.0
                                total = round(cash_spent + fee, 2)
                                if qty > 0:
                                    rate = round((total - fee) / qty, 4)

                            timestamp = asset_tx.get("credited_at") or op.get("created_at") or now

                            transactions_to_save.append({
                                "external_id": f"bp_op_{op_id}",
                                "broker": "bitpanda",
                                "timestamp": timestamp,
                                "type": "BUY",
                                "symbol": sym,
                                "name": name,
                                "asset_class": cat,
                                "quantity": qty,
                                "price": rate,
                                "price_currency": "EUR",
                                "total_amount": total,
                                "fee": fee,
                                "fee_currency": "EUR",
                                "realized_pnl_eur": 0.0,
                                "notes": "Bitpanda Stock Exchange Trade" if "stock_exchange" in op_type else "Bitpanda Buy"
                            })
                            continue

                    # 3. Sell operations (stock_exchange_sell, sell, etc.)
                    elif "sell" in op_type:
                        asset_tx = next((t for t in txs if t.get("asset_id") and t.get("flow") == "OUTGOING" and t.get("transaction_type") in ("sell", "transfer")), None)
                        if not asset_tx:
                            asset_tx = next((t for t in txs if t.get("asset_id") and t.get("flow") == "OUTGOING"), None)
                        cash_tx = next((t for t in txs if t.get("currency_id") and t.get("flow") == "INCOMING" and t.get("transaction_type") == "sell"), None)
                        fee_tx = next((t for t in txs if t.get("transaction_type") == "fee"), None)

                        if asset_tx:
                            aid = asset_tx.get("asset_id")
                            sym, name, cat = resolve_asset_info(aid, None, assets_meta, currencies_meta)
                            qty = float(asset_tx.get("asset_amount", {}).get("value", 0) or 0)
                            trade = asset_tx.get("trade") or (cash_tx.get("trade") if cash_tx else {}) or {}
                            rate = float(trade.get("rate", 0) or 0)

                            fee = 0.0
                            if fee_tx:
                                fee = float(fee_tx.get("asset_amount", {}).get("value", 0) or 0)
                            elif trade.get("fee"):
                                fee = float(trade["fee"].get("value", 0) or 0)

                            if rate > 0:
                                total = round(qty * rate, 2)
                            else:
                                cash_received = float(cash_tx.get("asset_amount", {}).get("value", 0) or 0) if cash_tx else 0.0
                                total = round(cash_received, 2)
                                if qty > 0:
                                    rate = round(total / qty, 4)

                            timestamp = asset_tx.get("credited_at") or op.get("created_at") or now

                            transactions_to_save.append({
                                "external_id": f"bp_op_{op_id}",
                                "broker": "bitpanda",
                                "timestamp": timestamp,
                                "type": "SELL",
                                "symbol": sym,
                                "name": name,
                                "asset_class": cat,
                                "quantity": qty,
                                "price": rate,
                                "price_currency": "EUR",
                                "total_amount": total,
                                "fee": fee,
                                "fee_currency": "EUR",
                                "realized_pnl_eur": 0.0,
                                "notes": "Bitpanda Stock Exchange Trade" if "stock_exchange" in op_type else "Bitpanda Sell"
                            })
                            continue

                    # 4. Swaps (swap, dust_swap)
                    elif "swap" in op_type:
                        out_asset = next((t for t in txs if t.get("asset_id") and t.get("flow") == "OUTGOING"), None)
                        in_asset = next((t for t in txs if t.get("asset_id") and t.get("flow") == "INCOMING"), None)
                        timestamp = (in_asset or out_asset or {}).get("credited_at") or op.get("created_at") or now

                        if out_asset:
                            aid = out_asset.get("asset_id")
                            sym, name, cat = resolve_asset_info(aid, None, assets_meta, currencies_meta)
                            qty = float(out_asset.get("asset_amount", {}).get("value", 0) or 0)
                            trade = out_asset.get("trade") or {}
                            rate = float(trade.get("rate", 0) or 0)
                            val = round(qty * rate, 2) if rate > 0 else 0.0
                            transactions_to_save.append({
                                "external_id": f"bp_op_{op_id}_sell",
                                "broker": "bitpanda",
                                "timestamp": timestamp,
                                "type": "SELL",
                                "symbol": sym,
                                "name": name,
                                "asset_class": cat,
                                "quantity": qty,
                                "price": rate,
                                "price_currency": "EUR",
                                "total_amount": val,
                                "fee": float(trade.get("fee", {}).get("value", 0) or 0),
                                "fee_currency": "EUR",
                                "realized_pnl_eur": 0.0,
                                "notes": "Bitpanda Swap (Sold)"
                            })
                        if in_asset:
                            aid = in_asset.get("asset_id")
                            sym, name, cat = resolve_asset_info(aid, None, assets_meta, currencies_meta)
                            qty = float(in_asset.get("asset_amount", {}).get("value", 0) or 0)
                            trade = in_asset.get("trade") or {}
                            rate = float(trade.get("rate", 0) or 0)
                            val = round(qty * rate, 2) if rate > 0 else 0.0
                            transactions_to_save.append({
                                "external_id": f"bp_op_{op_id}_buy",
                                "broker": "bitpanda",
                                "timestamp": timestamp,
                                "type": "BUY",
                                "symbol": sym,
                                "name": name,
                                "asset_class": cat,
                                "quantity": qty,
                                "price": rate,
                                "price_currency": "EUR",
                                "total_amount": val,
                                "fee": float(trade.get("fee", {}).get("value", 0) or 0),
                                "fee_currency": "EUR",
                                "realized_pnl_eur": 0.0,
                                "notes": "Bitpanda Swap (Bought)"
                            })
                        continue

                    # 5. Dividends (ca_dividend, dividend)
                    elif "dividend" in op_type:
                        inc_tx = next((t for t in txs if t.get("flow") == "INCOMING"), None)
                        levy_tx = next((t for t in txs if t.get("transaction_type") == "levy" or t.get("flow") == "OUTGOING"), None)
                        gross = float(inc_tx.get("asset_amount", {}).get("value", 0) or 0) if inc_tx else 0.0
                        tax = float(levy_tx.get("asset_amount", {}).get("value", 0) or 0) if levy_tx else 0.0
                        net = round(gross - tax, 2)
                        timestamp = (inc_tx.get("credited_at") if inc_tx else None) or op.get("created_at") or now

                        transactions_to_save.append({
                            "external_id": f"bp_op_{op_id}",
                            "broker": "bitpanda",
                            "timestamp": timestamp,
                            "type": "DIVIDEND",
                            "symbol": "EUR",
                            "name": "Corporate Action Dividend" if "ca" in op_type else "Bitpanda Dividend",
                            "asset_class": "cash",
                            "quantity": 1.0,
                            "price": gross,
                            "price_currency": "EUR",
                            "total_amount": net,
                            "fee": tax,
                            "fee_currency": "EUR",
                            "realized_pnl_eur": 0.0,
                            "notes": f"Bitpanda Dividend (Gross: €{gross:.2f}, Tax: €{tax:.2f})"
                        })
                        continue

                    # 6. Rewards (onetime_reward, earn_reward, staking_reward)
                    elif "reward" in op_type:
                        inc_tx = next((t for t in txs if t.get("flow") == "INCOMING"), None)
                        val = float(inc_tx.get("asset_amount", {}).get("value", 0) or 0) if inc_tx else 0.0
                        cid = inc_tx.get("currency_id") if inc_tx else None
                        aid = inc_tx.get("asset_id") if inc_tx else None
                        sym, name, cat = resolve_asset_info(aid, cid, assets_meta, currencies_meta)
                        timestamp = (inc_tx.get("credited_at") if inc_tx else None) or op.get("created_at") or now

                        transactions_to_save.append({
                            "external_id": f"bp_op_{op_id}",
                            "broker": "bitpanda",
                            "timestamp": timestamp,
                            "type": "DIVIDEND",
                            "symbol": sym,
                            "name": "Bitpanda Reward",
                            "asset_class": cat,
                            "quantity": 1.0 if cat == "cash" else val,
                            "price": val if cat == "cash" else 0.0,
                            "price_currency": "EUR",
                            "total_amount": val,
                            "fee": 0.0,
                            "fee_currency": "EUR",
                            "realized_pnl_eur": 0.0,
                            "notes": "Bitpanda Reward"
                        })
                        continue

                    # 7. Deposits / Withdrawals
                    elif op_type in ("deposit", "withdrawal"):
                        tx = next((t for t in txs if t.get("asset_amount")), None)
                        if tx:
                            val = float(tx.get("asset_amount", {}).get("value", 0) or 0)
                            fee = float(tx.get("fee_amount", {}).get("value", 0) or 0)
                            sym, name, cat = resolve_asset_info(tx.get("asset_id"), tx.get("currency_id"), assets_meta, currencies_meta)
                            act = "DEPOSIT" if op_type == "deposit" else "WITHDRAWAL"
                            transactions_to_save.append({
                                "external_id": f"bp_op_{op_id}",
                                "broker": "bitpanda",
                                "timestamp": tx.get("credited_at") or op.get("created_at") or now,
                                "type": act,
                                "symbol": sym,
                                "name": f"{sym} Deposit" if act == "DEPOSIT" else f"{sym} Withdrawal",
                                "asset_class": cat,
                                "quantity": val,
                                "price": 1.0 if cat == "cash" else 0.0,
                                "price_currency": "EUR",
                                "total_amount": val,
                                "fee": fee,
                                "fee_currency": "EUR",
                                "realized_pnl_eur": 0.0,
                                "notes": f"Bitpanda {act.title()}"
                            })
                        continue
            except Exception as e:
                logger.warning(f"Error fetching Bitpanda operations: {e}")

        # Fallback to legacy API if /v1/portfolio failed
        else:
            logger.warning(f"Public API /v1/portfolio returned {portfolio_resp.status_code}, falling back to legacy API")
            legacy_headers = {"X-API-KEY": clean_key, "Accept": "application/json"}
            # Fetch fiat wallets
            try:
                resp_fiat = await client.get(f"{BITPANDA_API_URL}/fiatwallets", headers=legacy_headers)
                if resp_fiat.status_code == 200:
                    for fw in resp_fiat.json().get("data", []):
                        fw_attrs = fw.get("attributes", {})
                        bal = float(fw_attrs.get("balance", 0) or 0)
                        if bal <= 0.001:
                            continue
                        currency_sym = (fw_attrs.get("fiat_symbol") or "EUR").upper()
                        val_eur = convert_to_eur(bal, currency_sym, fx_rates)
                        holdings_to_save.append({
                            "broker": "bitpanda",
                            "account_id": str(fw.get("id")),
                            "symbol": currency_sym,
                            "name": fw_attrs.get("name") or f"{currency_sym} Cash",
                            "asset_class": "cash",
                            "quantity": bal,
                            "currency": currency_sym,
                            "cost_basis": bal,
                            "cost_basis_eur": val_eur,
                            "current_price": 1.0,
                            "current_price_eur": round(val_eur / bal, 4) if bal else 1.0,
                            "current_value": bal,
                            "current_value_eur": val_eur,
                            "unrealized_pnl_eur": 0.0,
                            "unrealized_pnl_percent": 0.0,
                            "last_updated": now
                        })
            except Exception as e:
                logger.error(f"Legacy fiat wallets error: {e}")

    # Save to SQLite / Turso
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute("DELETE FROM holdings WHERE broker = 'bitpanda'")
        
        for h in holdings_to_save:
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

        # Remove old cluttered Bitpanda API operations before inserting the consolidated ones
        cursor.execute("DELETE FROM transactions WHERE broker = 'bitpanda' AND external_id LIKE 'bp_op_%'")

        for t in transactions_to_save:
            cursor.execute("""
                INSERT INTO transactions (
                    external_id, broker, timestamp, type, symbol, name, asset_class,
                    quantity, price, price_currency, total_amount, fee, fee_currency,
                    realized_pnl_eur, notes
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT (external_id) DO NOTHING
            """, (
                t["external_id"], t["broker"], t["timestamp"], t["type"], t["symbol"],
                t["name"], t["asset_class"], t["quantity"], t["price"], t["price_currency"],
                t["total_amount"], t["fee"], t["fee_currency"], t["realized_pnl_eur"], t["notes"]
            ))
            
        conn.commit()

    set_setting("last_bitpanda_sync", now)
    return {
        "success": True,
        "message": f"Bitpanda sync completed: {len(holdings_to_save)} holdings updated (Stocks, ETFs, Crypto, Cash).",
        "holdings_count": len(holdings_to_save)
    }

def parse_bitpanda_csv(content: str, fx_rates: dict) -> dict:
    """Parse Bitpanda exported trades/transactions CSV and insert into database."""
    lines = content.splitlines()
    if not lines:
        return {"success": False, "message": "Uploaded file is empty"}
    
    reader = csv.DictReader(lines)
    imported_count = 0
    now = datetime.now().isoformat()
    
    with get_db() as conn:
        cursor = conn.cursor()
        for row in reader:
            tx_id = row.get("Transaction ID") or row.get("Transaktions-ID") or row.get("id") or ""
            timestamp = row.get("Timestamp") or row.get("Zeitstempel") or row.get("Date") or now
            tx_type = (row.get("Transaction Type") or row.get("Transaktionsart") or row.get("Type") or "BUY").upper()
            
            if "BUY" in tx_type or "KAUF" in tx_type:
                action = "BUY"
            elif "SELL" in tx_type or "VERKAUF" in tx_type:
                action = "SELL"
            elif "DEPOSIT" in tx_type or "EINZAHLUNG" in tx_type:
                action = "DEPOSIT"
            elif "WITHDRAW" in tx_type or "AUSZAHLUNG" in tx_type:
                action = "WITHDRAWAL"
            else:
                action = tx_type
                
            amount_fiat_str = row.get("Amount Fiat") or row.get("Fiat-Betrag") or "0"
            fiat_curr = (row.get("Fiat") or "EUR").upper()
            amount_asset_str = row.get("Amount Asset") or row.get("Asset-Betrag") or "0"
            asset_sym = (row.get("Asset") or row.get("Cryptocoin") or "").upper()
            
            try:
                amount_fiat = abs(float(str(amount_fiat_str).replace(",", ".")))
                amount_asset = abs(float(str(amount_asset_str).replace(",", ".")))
            except ValueError:
                continue
                
            price = round(amount_fiat / amount_asset, 4) if amount_asset > 0 else 0.0
            ext_id = f"bp_csv_{tx_id}" if tx_id else f"bp_csv_{timestamp}_{asset_sym}_{action}"
            
            cursor.execute("""
                INSERT INTO transactions (
                    external_id, broker, timestamp, type, symbol, name, asset_class,
                    quantity, price, price_currency, total_amount, fee, fee_currency,
                    realized_pnl_eur, notes
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT (external_id) DO NOTHING
            """, (
                ext_id, "bitpanda", timestamp, action, asset_sym, asset_sym, "stock" if "ETF" in asset_sym else "crypto",
                amount_asset, price, fiat_curr, amount_fiat, 0.0, fiat_curr, 0.0, "Bitpanda CSV Import"
            ))
            imported_count += 1
            
        conn.commit()
        
    return {"success": True, "message": f"Successfully parsed and imported {imported_count} records from Bitpanda CSV."}

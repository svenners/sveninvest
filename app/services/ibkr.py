import asyncio
import csv
import io
import logging
import xml.etree.ElementTree as ET
from datetime import datetime
import httpx
from app.config import IBKR_FLEX_SEND_URL, IBKR_FLEX_GET_URL
from app.database import get_db, set_setting
from app.services.market_data import convert_to_eur

logger = logging.getLogger(__name__)

def format_ibkr_error(err_code: str, err_msg: str) -> str:
    """Provide clear, actionable diagnostics for known IBKR error codes."""
    if err_code == "1001":
        return "IBKR Error [1001]: Statement could not be generated. In IBKR Client Portal, verify your Activity Flex Query has Date Period set to 'Last 30 Calendar Days' (or 'Current Year') and contains 'Open Positions'."
    elif err_code == "1025":
        return "IBKR Error [1025]: Too many failed attempts cooldown. Please wait 10-15 minutes or generate a fresh Flex Token in IBKR Portal."
    elif err_code == "1018":
        return "IBKR Error [1018]: Rate limit exceeded (max 10 reqs/min). Please wait a moment."
    elif err_code == "1012":
        return "IBKR Error [1012]: Flex Token expired or invalid. Please generate a new token in IBKR Portal."
    return f"IBKR Error [{err_code}]: {err_msg}"

async def test_ibkr_flex_connection(token: str, query_id: str) -> dict:
    """Validate IBKR Flex Web Service Token and Query ID."""
    if not token or not query_id:
        return {"success": False, "message": "Both Flex Token and Query ID are required."}
    
    clean_token = token.strip()
    clean_query = query_id.strip()
    
    url = f"{IBKR_FLEX_SEND_URL}?t={clean_token}&q={clean_query}&v=3"
    try:
        async with httpx.AsyncClient(timeout=12.0, follow_redirects=True) as client:
            resp = await client.get(url)
            if resp.status_code != 200:
                return {"success": False, "message": f"IBKR returned HTTP {resp.status_code}"}
            
            root = ET.fromstring(resp.text)
            status = root.findtext("Status")
            if status == "Success":
                ref_code = root.findtext("ReferenceCode")
                return {"success": True, "message": f"Credentials verified! Reference code generated: {ref_code}"}
            else:
                err_code = root.findtext("ErrorCode") or "Unknown"
                err_msg = root.findtext("ErrorMessage") or "Unknown error"
                return {"success": False, "message": format_ibkr_error(err_code, err_msg)}
    except ET.ParseError:
        return {"success": False, "message": "Failed to parse IBKR XML response."}
    except Exception as e:
        return {"success": False, "message": f"Connection error: {str(e)}"}

async def sync_ibkr_flex(token: str, query_id: str, fx_rates: dict) -> dict:
    """Execute IBKR Flex Web Service workflow and update database."""
    if not token or not query_id:
        return {"success": False, "message": "Missing IBKR Flex credentials."}
        
    clean_token = token.strip()
    clean_query = query_id.strip()
    
    # Step 1: Send Request
    send_url = f"{IBKR_FLEX_SEND_URL}?t={clean_token}&q={clean_query}&v=3"
    ref_code = None
    
    async with httpx.AsyncClient(timeout=20.0, follow_redirects=True) as client:
        try:
            resp = await client.get(send_url)
            if resp.status_code != 200:
                return {"success": False, "message": f"IBKR request failed with HTTP {resp.status_code}"}
            root = ET.fromstring(resp.text)
            status = root.findtext("Status")
            if status != "Success":
                err_code = root.findtext("ErrorCode") or "Unknown"
                err_msg = root.findtext("ErrorMessage") or "Unknown error"
                return {"success": False, "message": format_ibkr_error(err_code, err_msg)}
            ref_code = root.findtext("ReferenceCode")
        except Exception as e:
            return {"success": False, "message": f"Error initiating IBKR Flex query: {e}"}

        # Step 2: Poll for statement
        get_url = f"{IBKR_FLEX_GET_URL}?q={ref_code}&t={clean_token}&v=3"
        xml_content = None
        max_attempts = 10
        
        for attempt in range(max_attempts):
            await asyncio.sleep(2.0)  # Wait for IBKR statement generator
            try:
                stmt_resp = await client.get(get_url)
                if stmt_resp.status_code != 200:
                    continue
                
                # Check if it returned a warning / in progress
                if "<ErrorCode>1003</ErrorCode>" in stmt_resp.text:
                    logger.info(f"IBKR statement in progress, polling attempt {attempt + 1}/{max_attempts}...")
                    continue
                
                # Check for success statement or other errors
                if "<FlexStatementResponse" in stmt_resp.text and "<Status>Fail</Status>" in stmt_resp.text:
                    err_root = ET.fromstring(stmt_resp.text)
                    err_msg = err_root.findtext("ErrorMessage")
                    return {"success": False, "message": f"IBKR polling error: {err_msg}"}
                    
                xml_content = stmt_resp.text
                break
            except Exception as e:
                logger.warning(f"IBKR poll attempt {attempt} error: {e}")

    if not xml_content:
        return {"success": False, "message": "Timed out waiting for IBKR Flex statement generation."}

    # Step 3: Parse Statement XML
    try:
        root = ET.fromstring(xml_content)
    except ET.ParseError as e:
        return {"success": False, "message": f"Failed to parse IBKR statement XML: {e}"}

    holdings = []
    transactions = []
    now = datetime.now().isoformat()

    # Parse Open Positions
    for pos in root.findall(".//OpenPosition"):
        account_id = pos.get("accountId", "IBKR")
        symbol = pos.get("symbol", "").strip()
        desc = pos.get("description", symbol)
        category_code = pos.get("assetCategory", "STK").upper()
        currency = pos.get("currency", "USD").upper()
        
        try:
            quantity = float(pos.get("position", 0))
            if abs(quantity) <= 0.0001:
                continue
            mark_price = float(pos.get("markPrice", 0))
            position_value = float(pos.get("positionValue", 0))
            cost_basis_price = float(pos.get("costBasisPrice", 0))
            cost_basis_money = float(pos.get("costBasisMoney", 0))
            unrealized_pnl = float(pos.get("unrealizedPnL", 0))
        except ValueError:
            continue

        # Map Asset Category
        if category_code in ("STK", "ETF"):
            asset_class = "etf" if "ETF" in desc.upper() or "ISHARES" in desc.upper() or "VANGUARD" in desc.upper() else "stock"
        elif category_code in ("OPT", "FOP", "WAR"):
            asset_class = "options"
        elif category_code in ("BOND", "BILL"):
            asset_class = "bonds"
        elif category_code in ("COMM", "METL"):
            asset_class = "commodity"
        elif category_code == "CASH":
            asset_class = "cash"
        else:
            asset_class = "stock"

        val_eur = convert_to_eur(position_value, currency, fx_rates)
        cost_eur = convert_to_eur(cost_basis_money, currency, fx_rates)
        price_eur = convert_to_eur(mark_price, currency, fx_rates)
        pnl_eur = round(val_eur - cost_eur, 2)
        pnl_pct = round((pnl_eur / cost_eur) * 100, 2) if cost_eur > 0 else 0.0

        holdings.append({
            "broker": "ibkr",
            "account_id": account_id,
            "symbol": symbol,
            "name": desc,
            "asset_class": asset_class,
            "quantity": quantity,
            "currency": currency,
            "cost_basis": cost_basis_money,
            "cost_basis_eur": cost_eur,
            "current_price": mark_price,
            "current_price_eur": price_eur,
            "current_value": position_value,
            "current_value_eur": val_eur,
            "unrealized_pnl_eur": pnl_eur,
            "unrealized_pnl_percent": pnl_pct,
            "last_updated": now
        })

    # Parse Cash Balances
    for cash in root.findall(".//CashReportCurrency"):
        currency = cash.get("currency", "").upper()
        if not currency or currency == "BASE_SUMMARY":
            continue
        account_id = cash.get("accountId", "IBKR")
        try:
            ending_cash = float(cash.get("endingCash", 0))
            if abs(ending_cash) <= 0.01:
                continue
        except ValueError:
            continue

        val_eur = convert_to_eur(ending_cash, currency, fx_rates)
        holdings.append({
            "broker": "ibkr",
            "account_id": account_id,
            "symbol": f"CASH_{currency}",
            "name": f"IBKR Cash ({currency})",
            "asset_class": "cash",
            "quantity": ending_cash,
            "currency": currency,
            "cost_basis": ending_cash,
            "cost_basis_eur": val_eur,
            "current_price": 1.0,
            "current_price_eur": round(val_eur / ending_cash, 4) if ending_cash else 1.0,
            "current_value": ending_cash,
            "current_value_eur": val_eur,
            "unrealized_pnl_eur": 0.0,
            "unrealized_pnl_percent": 0.0,
            "last_updated": now
        })

    # Parse Trades
    for tr in root.findall(".//Trade"):
        tx_id = tr.get("transactionID") or tr.get("ibExecId") or ""
        sym = tr.get("symbol", "").strip()
        desc = tr.get("description", sym)
        buy_sell = (tr.get("buySell") or "BUY").upper()
        curr = tr.get("currency", "USD").upper()
        date_str = tr.get("dateTime", now)
        
        try:
            qty = abs(float(tr.get("quantity", 0)))
            trade_price = float(tr.get("tradePrice", 0))
            proceeds = abs(float(tr.get("proceeds", 0)))
            comm = abs(float(tr.get("ibCommission", 0)))
            pnl = float(tr.get("realizedPnL", 0))
        except ValueError:
            continue

        pnl_eur = convert_to_eur(pnl, curr, fx_rates)

        transactions.append({
            "external_id": f"ibkr_flex_{tx_id}" if tx_id else f"ibkr_flex_{sym}_{date_str}_{qty}",
            "broker": "ibkr",
            "timestamp": date_str,
            "type": buy_sell,
            "symbol": sym,
            "name": desc,
            "asset_class": "stock",
            "quantity": qty,
            "price": trade_price,
            "price_currency": curr,
            "total_amount": proceeds,
            "fee": comm,
            "fee_currency": curr,
            "realized_pnl_eur": pnl_eur,
            "notes": "IBKR Flex Query Sync"
        })

    # Save to SQLite
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute("DELETE FROM holdings WHERE broker = 'ibkr'")
        for h in holdings:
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

        for t in transactions:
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

    set_setting("last_ibkr_sync", now)
    return {
        "success": True,
        "message": f"IBKR Flex sync successful: {len(holdings)} holdings and {len(transactions)} trades recorded.",
        "holdings_count": len(holdings)
    }

def parse_ibkr_csv(content: str, fx_rates: dict) -> dict:
    """Parse IBKR Activity Statement CSV file (Open Positions, Trades, Cash Report)."""
    lines = content.splitlines()
    if not lines:
        return {"success": False, "message": "Uploaded file is empty"}

    sections = {}
    current_section = None
    header_row = None

    # Group CSV lines by section
    reader = csv.reader(lines)
    for row in reader:
        if not row:
            continue
        section_name = row[0].strip()
        row_type = row[1].strip() if len(row) > 1 else ""

        if row_type == "Header":
            sections[section_name] = {"headers": [c.strip() for c in row[2:]], "data": []}
            current_section = section_name
        elif row_type == "Data" and current_section in sections:
            sections[current_section]["data"].append([c.strip() for c in row[2:]])

    holdings = []
    transactions = []
    now = datetime.now().isoformat()

    # 1. Parse Open Positions section
    if "Open Positions" in sections:
        headers = sections["Open Positions"]["headers"]
        rows = sections["Open Positions"]["data"]
        
        for r in rows:
            row_dict = dict(zip(headers, r))
            discriminator = row_dict.get("DataDiscriminator", "")
            if discriminator and discriminator != "Summary":
                continue
                
            symbol = row_dict.get("Symbol", "").strip()
            if not symbol or symbol == "Total":
                continue
                
            desc = row_dict.get("Description") or symbol
            currency = (row_dict.get("Currency") or "USD").upper()
            cat = row_dict.get("Asset Category", "Stocks").upper()
            
            try:
                quantity = float(row_dict.get("Quantity", 0).replace(",", ""))
                if abs(quantity) <= 0.0001:
                    continue
                cost_price = float(row_dict.get("Cost Price", 0).replace(",", ""))
                cost_basis = float(row_dict.get("Cost Basis", 0).replace(",", ""))
                close_price = float(row_dict.get("Close Price", 0).replace(",", ""))
                val = float(row_dict.get("Value", 0).replace(",", ""))
                unrealized_pnl = float(row_dict.get("Unrealized P/L", 0).replace(",", ""))
            except (ValueError, AttributeError):
                continue

            asset_class = "etf" if "ETF" in cat or "ETF" in desc.upper() else "stock"
            val_eur = convert_to_eur(val, currency, fx_rates)
            cost_eur = convert_to_eur(cost_basis, currency, fx_rates)
            price_eur = convert_to_eur(close_price, currency, fx_rates)
            pnl_eur = round(val_eur - cost_eur, 2)
            pnl_pct = round((pnl_eur / cost_eur) * 100, 2) if cost_eur > 0 else 0.0

            holdings.append({
                "broker": "ibkr",
                "account_id": "IBKR_CSV",
                "symbol": symbol,
                "name": desc,
                "asset_class": asset_class,
                "quantity": quantity,
                "currency": currency,
                "cost_basis": cost_basis,
                "cost_basis_eur": cost_eur,
                "current_price": close_price,
                "current_price_eur": price_eur,
                "current_value": val,
                "current_value_eur": val_eur,
                "unrealized_pnl_eur": pnl_eur,
                "unrealized_pnl_percent": pnl_pct,
                "last_updated": now
            })

    # 2. Parse Cash Report section
    if "Cash Report" in sections:
        headers = sections["Cash Report"]["headers"]
        rows = sections["Cash Report"]["data"]
        for r in rows:
            row_dict = dict(zip(headers, r))
            currency = row_dict.get("Currency", "").upper()
            if not currency or currency.startswith("BASE_") or currency == "TOTAL":
                continue
            try:
                ending_cash = float(row_dict.get("Ending Cash", 0).replace(",", ""))
                if abs(ending_cash) <= 0.01:
                    continue
            except (ValueError, AttributeError):
                continue

            val_eur = convert_to_eur(ending_cash, currency, fx_rates)
            holdings.append({
                "broker": "ibkr",
                "account_id": "IBKR_CSV",
                "symbol": f"CASH_{currency}",
                "name": f"IBKR Cash ({currency})",
                "asset_class": "cash",
                "quantity": ending_cash,
                "currency": currency,
                "cost_basis": ending_cash,
                "cost_basis_eur": val_eur,
                "current_price": 1.0,
                "current_price_eur": round(val_eur / ending_cash, 4) if ending_cash else 1.0,
                "current_value": ending_cash,
                "current_value_eur": val_eur,
                "unrealized_pnl_eur": 0.0,
                "unrealized_pnl_percent": 0.0,
                "last_updated": now
            })

    # 3. Parse Trades section
    if "Trades" in sections:
        headers = sections["Trades"]["headers"]
        rows = sections["Trades"]["data"]
        for r in rows:
            row_dict = dict(zip(headers, r))
            discriminator = row_dict.get("DataDiscriminator", "")
            if discriminator and discriminator != "Order":
                continue
            symbol = row_dict.get("Symbol", "").strip()
            if not symbol or symbol == "Total":
                continue
            date_time = row_dict.get("Date/Time", now)
            currency = (row_dict.get("Currency") or "USD").upper()
            try:
                qty = float(row_dict.get("Quantity", 0).replace(",", ""))
                price = float(row_dict.get("T. Price", 0).replace(",", ""))
                proceeds = float(row_dict.get("Proceeds", 0).replace(",", ""))
                comm = float(row_dict.get("Comm/Fee", 0).replace(",", ""))
                pnl = float(row_dict.get("Realized P/L", 0).replace(",", ""))
            except (ValueError, AttributeError):
                continue

            action = "BUY" if qty > 0 else "SELL"
            pnl_eur = convert_to_eur(pnl, currency, fx_rates)
            
            transactions.append({
                "external_id": f"ibkr_csv_{symbol}_{date_time}_{qty}",
                "broker": "ibkr",
                "timestamp": date_time,
                "type": action,
                "symbol": symbol,
                "name": symbol,
                "asset_class": "stock",
                "quantity": abs(qty),
                "price": price,
                "price_currency": currency,
                "total_amount": abs(proceeds),
                "fee": abs(comm),
                "fee_currency": currency,
                "realized_pnl_eur": pnl_eur,
                "notes": "IBKR CSV Import"
            })

    if not holdings and not transactions:
        return {"success": False, "message": "No positions or trades found. Ensure this is an IBKR Activity Statement CSV."}

    # Save to SQLite
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute("DELETE FROM holdings WHERE broker = 'ibkr'")
        for h in holdings:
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

        for t in transactions:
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

    set_setting("last_ibkr_sync", now)
    return {
        "success": True,
        "message": f"IBKR CSV imported: {len(holdings)} holdings and {len(transactions)} trades recorded.",
        "holdings_count": len(holdings)
    }

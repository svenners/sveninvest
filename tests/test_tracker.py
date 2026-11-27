import unittest
import os
import json
from datetime import datetime

# Configure test environment
os.environ["TESTING"] = "1"

from app.database import init_db, get_db, set_setting, get_setting
from app.services.market_data import convert_to_eur
from app.services.portfolio import (
    get_portfolio_summary,
    get_holdings_list,
    get_charts_data
)
from app.services.bitpanda import parse_bitpanda_csv
from app.services.ibkr import parse_ibkr_csv

class TestSvenInvest(unittest.TestCase):
    def setUp(self):
        init_db()
        with get_db() as conn:
            cursor = conn.cursor()
            cursor.execute("DELETE FROM holdings")
            cursor.execute("DELETE FROM transactions")
            cursor.execute("DELETE FROM portfolio_snapshots")
            conn.commit()

    def test_settings(self):
        set_setting("test_key", "test_value_123")
        val = get_setting("test_key")
        self.assertEqual(val, "test_value_123")

    def test_fx_conversion(self):
        rates = {"USD": 0.92, "GBP": 1.17, "EUR": 1.0}
        self.assertEqual(convert_to_eur(100.0, "EUR", rates), 100.0)
        self.assertEqual(convert_to_eur(100.0, "USD", rates), 92.0)
        self.assertEqual(convert_to_eur(100.0, "GBP", rates), 117.0)

    def test_bitpanda_csv_parsing(self):
        sample_csv = (
            "Transaction ID,Timestamp,Transaction Type,In/Out,Amount Fiat,Fiat,Amount Asset,Asset\n"
            "tx_101,2024-01-15T12:00:00Z,Buy,Incoming,500.00,EUR,0.0125,BTC\n"
            "tx_102,2024-02-10T15:30:00Z,Buy,Incoming,250.00,EUR,0.1,ETH\n"
        )
        res = parse_bitpanda_csv(sample_csv, {"EUR": 1.0})
        self.assertTrue(res["success"])
        
        with get_db() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT COUNT(*) as c FROM transactions WHERE broker = 'bitpanda'")
            count = cursor.fetchone()["c"]
            self.assertEqual(count, 2)

    def test_ibkr_csv_parsing(self):
        sample_ibkr_csv = (
            "Open Positions,Header,DataDiscriminator,Asset Category,Currency,Symbol,Quantity,Mult,Cost Price,Cost Basis,Close Price,Value,Unrealized P/L,% of NAV\n"
            "Open Positions,Data,Summary,Stocks,USD,AAPL,10,1,150.00,1500.00,200.00,2000.00,500.00,10.0\n"
            "Cash Report,Header,Currency,Starting Cash,Deposits & Withdrawals,Dividends,Interest,Ending Cash\n"
            "Cash Report,Data,USD,1000.00,0,0,0,1000.00\n"
        )
        res = parse_ibkr_csv(sample_ibkr_csv, {"USD": 0.92, "EUR": 1.0})
        self.assertTrue(res["success"])
        
        holdings = get_holdings_list()
        self.assertEqual(len(holdings), 2)
        symbols = [h["symbol"] for h in holdings]
        self.assertIn("AAPL", symbols)
        self.assertIn("CASH_USD", symbols)

    def test_portfolio_summary_and_metrics(self):
        with get_db() as conn:
            cursor = conn.cursor()
            now = datetime.now().isoformat()
            # 1 Bitpanda holding (BTC)
            cursor.execute("""
                INSERT INTO holdings (
                    broker, account_id, symbol, name, asset_class, quantity, currency,
                    cost_basis, cost_basis_eur, current_price, current_price_eur,
                    current_value, current_value_eur, unrealized_pnl_eur, unrealized_pnl_percent,
                    last_updated
                ) VALUES ('bitpanda', 'bp1', 'BTC', 'Bitcoin', 'crypto', 1.0, 'EUR', 50000.0, 50000.0, 60000.0, 60000.0, 60000.0, 60000.0, 10000.0, 20.0, ?)
            """, (now,))
            
            # 1 IBKR holding (VWCE)
            cursor.execute("""
                INSERT INTO holdings (
                    broker, account_id, symbol, name, asset_class, quantity, currency,
                    cost_basis, cost_basis_eur, current_price, current_price_eur,
                    current_value, current_value_eur, unrealized_pnl_eur, unrealized_pnl_percent,
                    last_updated
                ) VALUES ('ibkr', 'U123', 'VWCE', 'Vanguard All-World', 'etf', 100.0, 'EUR', 10000.0, 10000.0, 120.0, 120.0, 12000.0, 12000.0, 2000.0, 20.0, ?)
            """, (now,))
            conn.commit()

        summary = get_portfolio_summary()
        self.assertEqual(summary["total_net_worth_eur"], 72000.0)
        self.assertEqual(summary["bitpanda_total_eur"], 60000.0)
        self.assertEqual(summary["ibkr_total_eur"], 12000.0)
        self.assertEqual(summary["crypto_total_eur"], 60000.0)
        self.assertEqual(summary["stock_total_eur"], 12000.0)
        self.assertEqual(summary["total_unrealized_pnl_eur"], 12000.0)
        self.assertEqual(summary["total_unrealized_pnl_percent"], 20.0)

        charts = get_charts_data()
        self.assertIn("Bitpanda", charts["broker_allocation"]["labels"])
        self.assertIn("Interactive Brokers", charts["broker_allocation"]["labels"])

if __name__ == "__main__":
    unittest.main()

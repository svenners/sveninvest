import os
os.environ["TESTING"] = "1"
import unittest
from fastapi.testclient import TestClient
from app.main import app
from app.database import init_db

class TestAPIEndpoints(unittest.TestCase):
    def setUp(self):
        init_db()
        self.client = TestClient(app)

    def test_health_check(self):
        resp = self.client.get("/health")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()["status"], "ok")

    def test_dashboard_html(self):
        resp = self.client.get("/")
        self.assertEqual(resp.status_code, 200)
        self.assertIn("SvenInvest", resp.text)

    def test_demo_data_flow(self):
        # 1. Load demo data
        resp = self.client.post("/api/settings/demo-data")
        self.assertEqual(resp.status_code, 200)
        self.assertTrue(resp.json()["success"])

        # 2. Check summary
        sum_resp = self.client.get("/api/portfolio/summary")
        self.assertEqual(sum_resp.status_code, 200)
        summary = sum_resp.json()
        self.assertGreater(summary["total_net_worth_eur"], 50000)
        self.assertGreater(summary["bitpanda_total_eur"], 0)
        self.assertGreater(summary["ibkr_total_eur"], 0)

        # 3. Check holdings
        holdings_resp = self.client.get("/api/portfolio/holdings")
        self.assertEqual(holdings_resp.status_code, 200)
        holdings = holdings_resp.json()
        self.assertGreater(len(holdings), 3)

        # 4. Check charts
        charts_resp = self.client.get("/api/portfolio/charts")
        self.assertEqual(charts_resp.status_code, 200)
        charts = charts_resp.json()
        self.assertIn("Bitpanda", charts["broker_allocation"]["labels"])

        # 5. Check transactions
        tx_resp = self.client.get("/api/transactions")
        self.assertEqual(tx_resp.status_code, 200)
        self.assertGreater(tx_resp.json()["total"], 0)

    def test_manual_holding(self):
        payload = {
            "symbol": "GLD",
            "name": "Physical Gold Offline",
            "asset_class": "commodity",
            "quantity": 10.0,
            "currency": "EUR",
            "cost_basis": 700.0,
            "current_price": 75.0
        }
        resp = self.client.post("/api/portfolio/manual", json=payload)
        self.assertEqual(resp.status_code, 200)
        self.assertTrue(resp.json()["success"])

        holdings_resp = self.client.get("/api/portfolio/holdings?broker=manual")
        items = holdings_resp.json()
        self.assertTrue(any(i["symbol"] == "GLD" for i in items))

    def test_dividends_summary(self):
        resp = self.client.get("/api/dividends/summary")
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertIn("summary", data)
        self.assertIn("total_annual_income_eur", data["summary"])
        self.assertIn("monthly_forecast", data)
        self.assertIn("upcoming_events", data)
        self.assertEqual(len(data["monthly_forecast"]["labels"]), 12)

    def test_benchmarks_comparison(self):
        resp = self.client.get("/api/benchmarks?timeframe=1M")
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertIn("timeframe", data)
        self.assertEqual(data["timeframe"], "1M")
        self.assertIn("datasets", data)
        self.assertIn("portfolio", data["datasets"])
        self.assertIn("sp500", data["datasets"])
        self.assertIn("summary", data)

    def test_optional_basic_auth(self):
        # Without ADMIN_PASSWORD, access is open
        resp = self.client.get("/")
        self.assertEqual(resp.status_code, 200)

        # Set ADMIN_PASSWORD in environment
        os.environ["ADMIN_PASSWORD"] = "secret123"
        os.environ["ADMIN_USERNAME"] = "sven"
        try:
            # Unauthenticated request should be blocked
            unauth_resp = self.client.get("/")
            self.assertEqual(unauth_resp.status_code, 401)
            self.assertIn("WWW-Authenticate", unauth_resp.headers)

            # Health endpoint remains open for container healthchecks
            health_resp = self.client.get("/health")
            self.assertEqual(health_resp.status_code, 200)

            # Authenticated request succeeds
            auth_resp = self.client.get("/", auth=("sven", "secret123"))
            self.assertEqual(auth_resp.status_code, 200)
        finally:
            del os.environ["ADMIN_PASSWORD"]
            del os.environ["ADMIN_USERNAME"]

    def test_historical_net_worth(self):
        resp = self.client.get("/api/history/net-worth?timeframe=ALL")
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertIn("timeframe", data)
        self.assertIn("labels", data)
        self.assertIn("datasets", data)
        self.assertIn("net_worth", data["datasets"])
        self.assertIn("summary", data)

    def test_historical_reports(self):
        resp = self.client.get("/api/history/reports")
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertIn("monthly", data)
        self.assertIn("annual", data)

    def test_snapshot_trigger(self):
        resp = self.client.post("/api/history/snapshot")
        self.assertEqual(resp.status_code, 200)
        self.assertTrue(resp.json()["success"])

    def test_snapshots_export_csv(self):
        resp = self.client.get("/api/history/export-csv")
        self.assertEqual(resp.status_code, 200)
        self.assertIn("text/csv", resp.headers["content-type"])
        self.assertIn("Total_Net_Worth_EUR", resp.text)

    def test_auto_sync_settings(self):
        # 1. Get initial status
        resp = self.client.get("/api/settings/auto-sync")
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertIn("enabled", data)
        self.assertIn("interval_hours", data)

        # 2. Update status
        post_resp = self.client.post("/api/settings/auto-sync", json={"enabled": True, "interval_hours": 12})
        self.assertEqual(post_resp.status_code, 200)
        self.assertTrue(post_resp.json()["success"])

        # 3. Verify updated
        verify_resp = self.client.get("/api/settings/auto-sync")
        self.assertEqual(verify_resp.json()["interval_hours"], 12)

    def test_cron_sync_endpoint(self):
        # 1. Without CRON_SECRET configured
        os.environ.pop("CRON_SECRET", None)
        resp = self.client.get("/api/cron/sync")
        self.assertEqual(resp.status_code, 200)
        self.assertTrue(resp.json()["success"])

        # 2. With CRON_SECRET configured - invalid auth
        os.environ["CRON_SECRET"] = "super-secret-cron-key"
        resp_unauth = self.client.get("/api/cron/sync")
        self.assertEqual(resp_unauth.status_code, 401)

        # 3. With CRON_SECRET configured - valid auth
        resp_auth = self.client.get(
            "/api/cron/sync",
            headers={"Authorization": "Bearer super-secret-cron-key"}
        )
        self.assertEqual(resp_auth.status_code, 200)
        self.assertTrue(resp_auth.json()["success"])
        os.environ.pop("CRON_SECRET", None)

if __name__ == "__main__":
    unittest.main()




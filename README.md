# SvenInvest 📈

**SvenInvest** is a privacy-first, local-hosted investment tracking application engineered to unify your portfolio across both **Bitpanda** and **Interactive Brokers (IBKR)** into a single, high-performance dashboard.

---

## ✨ Features

- **Consolidated Net Worth**: Automatically calculates your combined net worth in EUR with real-time multi-currency conversion (USD, GBP, CHF) via European Central Bank feeds.
- **Bitpanda Integration**:
  - Live automated API sync for Cryptocurrencies, Precious Metals, Fractional Stocks, and Cash Wallets.
  - Bitpanda Trades CSV import fallback.
- **Interactive Brokers (IBKR) Integration**:
  - Automated **IBKR Flex Web Service** sync using your personal Flex Token & Query ID.
  - IBKR Activity Statement CSV drag-and-drop import fallback.
- **Visual Analytics**:
  - Dynamic **Asset Allocation** Doughnut Chart (Crypto, Equities, ETFs, Metals, Cash).
  - **Broker Split** Breakdown (Bitpanda vs. IBKR).
  - **Top Holdings** Ranking by market weight.
- **Benchmark Comparisons**:
  - Compare your overall portfolio performance against top benchmarks: **S&P 500 (`SPY`)**, **MSCI World (`URTH`)**, and **Bitcoin (`BTC-EUR`)**.
  - Interactive multi-line comparison chart with normalized % return curves over multiple timeframes (`1M`, `3M`, `6M`, `1Y`, `YTD`, `ALL`).
  - Automatic **Alpha Calculation** showing outperformance vs. major index benchmarks.
- **Dividend Calendar & Forecasting**:
  - Live dividend yield and annual rate calculation for all stock and ETF holdings.
  - Key portfolio yield metrics: **Total Annual Dividend Income (€)**, **Monthly Average (€)**, **Portfolio Dividend Yield (%)**, and **Yield on Cost (%)**.
  - **12-Month Projected Income Chart** showing expected cash flow for every calendar month (Jan - Dec).
  - **Upcoming Payout Calendar** detailing ex-dividend dates, payment dates, frequencies, and estimated payouts.
- **Historical Net Worth & Performance Reports**:
  - Interactive multi-line wealth curve tracking your total net worth over time (`1W`, `1M`, `3M`, `6M`, `1Y`, `YTD`, `ALL`).
  - Dual-mode visualization: Net Worth vs. Invested Capital (Cost Basis), Broker Split (Bitpanda vs. IBKR), and Asset Class breakdown.
  - **Monthly Performance Statements**: Accounting breakdown of starting net worth, deposits/inflows, withdrawals, ending net worth, market gain/loss (€), and return (%).
  - **Annual Investment Summary**: Multi-year comparison of net additions and capital growth.
  - One-click CSV Export of full historical snapshot ledger.
- **Automated Scheduled Auto-Sync**:
  - Native background scheduler polling Bitpanda API, IBKR Flex, European Central Bank FX rates, and dividends on a schedule.
  - Configurable frequency (1h, 2h, 6h, 12h, 24h) directly from the dashboard Settings tab with 1-click manual trigger.
  - Automated snapshot creation ensuring continuous historical tracking without manual intervention.
- **Holdings Management**:


  - Filterable by Broker and Asset Class.
  - Real-time Unrealized P&L (€ and %) calculations.
  - Ability to track offline/manual assets (e.g. cold storage hardware wallets, unlisted shares).
- **Transaction History**: Audit trail for all buys, sells, dividends, deposits, and fee breakdowns.
- **100% Privacy & Security**: All credentials, tokens, and financial data reside strictly on your local machine in a local SQLite database (`data/sveninvest.db`). Zero cloud telemetry.

---

## 🚀 Quick Start

### 1. Launch with One Click (Windows)
Double-click `run.bat` (or right-click `run.ps1` -> *Run with PowerShell*).

This script will automatically:
1. Verify the Python virtual environment (`.venv`).
2. Launch the backend server at `http://localhost:8000`.
3. Open your browser directly to the dashboard.

### 2. Manual Launch (Command Line)
```powershell
# Create venv and install dependencies
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt

# Start the dashboard server
.\.venv\Scripts\python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```
Open **[http://localhost:8000](http://localhost:8000)** in your browser.

---

## 🔑 Broker Setup Guides

### 🐼 Bitpanda Setup

1. Log in to [bitpanda.com](https://www.bitpanda.com/).
2. Click on your profile icon in the top right > **API Keys**.
3. Create a new API Key:
   - Name: `SvenInvest Tracker`
   - Permissions: Check **Read** for `Wallets` and `Trades`.
4. Copy the API key.
5. In SvenInvest, navigate to **Integrations > Bitpanda**, paste your key, click **Save Key**, and then click **Sync Bitpanda**.
> **Alternative**: You can also export your trades via CSV from Bitpanda's History page and drop it directly into the Bitpanda CSV upload box.

---

### 🏛️ Interactive Brokers (IBKR) Flex Web Service Setup

IBKR's Flex Web Service allows SvenInvest to fetch your open positions, trades, and cash balances securely without needing Trader Workstation (TWS) running.

#### Step 1: Create an Activity Flex Query
1. Log in to the [IBKR Client Portal](https://www.interactivebrokers.com/sso/resolver?action=portal).
2. Go to **Performance & Reports** > **Flex Queries**.
3. Next to **Activity Flex Query**, click the **+** (Create) icon.
4. Set **Query Name**: `SvenInvest Query`.
5. Under **Sections**, enable:
   - **Open Positions** (Summary)
   - **Cash Report**
   - **Trades** (Executions)
6. Under **General Configuration**:
   - Date Period: `Last 365 Calendar Days` (or your preferred range)
7. Save the query. Note down the **Query ID** (e.g., `987654`).

#### Step 2: Enable the Flex Web Service Token
1. On the same **Flex Queries** screen, find the **Flex Web Service** section (gear icon on the right).
2. Enable Flex Web Service and generate/copy your **Current Token**.

#### Step 3: Connect in SvenInvest
1. Open SvenInvest and go to **Integrations > Interactive Brokers**.
2. Paste your **Token** and **Query ID**.
3. Click **Save Credentials**, then click **Sync IBKR**.
> **Alternative**: You can also export an Activity Statement CSV from IBKR Client Portal (**Performance & Reports > Statements > Activity**) and drop it into the IBKR CSV upload box.

---

## 🧪 Testing

To run the automated test suite verifying SQLite schemas, parsers, and API endpoints:
```powershell
.\.venv\Scripts\python -m unittest discover tests
```

---

---

## 🌐 Self-Hosting Guide

### Method A: Docker & Docker Compose (Recommended)

1. **Clone or copy the repository** to your server:
   ```bash
   git clone <repo-url> /opt/sveninvest
   cd /opt/sveninvest
   ```

2. **Configure environment (Optional)** in `docker-compose.yml`:
   ```yaml
   environment:
     - ADMIN_USERNAME=admin
     - ADMIN_PASSWORD=your_secure_password # Enables HTTP Basic Auth
     - DATA_DIR=/app/data
   ```

3. **Start the container**:
   ```bash
   docker compose up -d
   ```
   *Your portfolio dashboard is now running at `http://<your-server-ip>:8000` with data persisted in `./data`.*

---

### Method B: Native Linux Service (Systemd + Nginx / Caddy)

1. **Install Python 3.12 and create virtual environment**:
   ```bash
   sudo apt update && sudo apt install python3 python3-venv python3-pip git -y
   git clone <repo-url> /opt/sveninvest
   cd /opt/sveninvest
   python3 -m venv .venv
   ./.venv/bin/pip install -r requirements.txt
   ```

2. **Install Systemd service**:
   ```bash
   sudo cp deploy/sveninvest.service /etc/systemd/system/
   sudo systemctl daemon-reload
   sudo systemctl enable --now sveninvest
   ```

3. **Configure Reverse Proxy with HTTPS**:
   * **With Caddy** (Zero-config automatic Let's Encrypt SSL):
     ```bash
     sudo cp deploy/Caddyfile /etc/caddy/Caddyfile
     # Edit your domain name in /etc/caddy/Caddyfile
     sudo systemctl reload caddy
     ```
   * **With Nginx + Certbot**:
     ```bash
     sudo cp deploy/nginx.conf /etc/nginx/sites-available/sveninvest
     sudo ln -s /etc/nginx/sites-available/sveninvest /etc/nginx/sites-enabled/
     sudo certbot --nginx -d invest.yourdomain.com
     ```

---

## 📁 Project Architecture

```
SvenInvest/
├── Dockerfile                # Production container specification
├── docker-compose.yml        # Docker Compose service definition
├── deploy/
│   ├── sveninvest.service    # Systemd service unit for Linux
│   ├── Caddyfile             # Caddy reverse proxy with auto HTTPS
│   └── nginx.conf            # Nginx reverse proxy configuration
├── app/
│   ├── config.py             # Base configuration, URLs, base currency
│   ├── database.py           # SQLite connection, schemas, settings store
│   ├── main.py               # FastAPI application entrypoint & optional auth
│   ├── models.py             # Pydantic schemas for holdings & transactions
│   ├── routers/
│   │   ├── benchmarks.py     # Relative performance & Alpha vs. S&P500, MSCI, BTC
│   │   ├── dividends.py      # Dividend forecast, 12-mo distribution & calendar
│   │   ├── integrations.py   # Bitpanda & IBKR sync endpoints
│   │   ├── portfolio.py      # Summary, holdings, chart data endpoints
│   │   ├── settings.py       # Configuration and 1-click Demo data
│   │   └── transactions.py   # Transaction history endpoints
│   ├── services/
│   │   ├── benchmarks.py     # Normalized time series & benchmark performance math
│   │   ├── bitpanda.py       # Bitpanda REST API (Public & Legacy) & CSV parser
│   │   ├── dividends.py      # Dividend payout schedules & Yahoo chart events engine
│   │   ├── ibkr.py           # IBKR Flex Web Service & CSV parser
│   │   ├── market_data.py    # ECB exchange rates & live price lookups
│   │   ├── portfolio.py      # Portfolio math, P&L aggregation, chart datasets
│   │   └── security.py       # Local token masking utilities
│   ├── static/
│   │   ├── css/style.css     # Dark fintech styling and animations
│   │   └── js/
│   │       ├── api.js        # Frontend API client
│   │       └── app.js        # UI reactive state & Chart.js rendering
│   └── templates/
│       └── index.html        # Clean, modern single-page dashboard
├── data/
│   └── sveninvest.db         # Local SQLite database (persisted via volume)
├── tests/
│   ├── test_api.py           # End-to-end API & Auth route tests
│   └── test_tracker.py       # Unit tests for parsers, math, and database
├── requirements.txt          # Python dependencies
├── run.bat                   # Double-click Windows launcher
└── run.ps1                   # PowerShell launcher
```


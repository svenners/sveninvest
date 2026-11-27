# SvenInvest: Vercel + Supabase Cloud Migration Manual

This guide walks you through migrating **SvenInvest** from a stateful VM to a **100% serverless, zero-maintenance architecture** on **Vercel** backed by **Supabase PostgreSQL**.

---

## 1. Architecture Overview

| Component | Previous Setup (Google Cloud VM) | New Serverless Architecture |
| :--- | :--- | :--- |
| **Compute** | Docker container running 24/7 on an `e2-micro` Linux VM | **Vercel Python Serverless ASGI** (`api/index.py`) |
| **Database** | Local SQLite file (`data/sveninvest.db`) | **Supabase Managed PostgreSQL** (with SSL Connection Pooler) |
| **Scheduled Auto-Sync** | In-memory `asyncio` background task | **Vercel Cron** (`GET /api/cron/sync` every 6 hours) |
| **Hosting Cost** | Always-Free GCP VM (requires OS updates, docker restarts) | **$0 / month** on Vercel Hobby + Supabase Free tiers |
| **Local Development** | SQLite | **Dual-mode**: Uses SQLite by default, or Supabase when `DATABASE_URL` is set |

---

## 2. Phase 1: Retrieve Your Supabase Connection String

1. Log in to your **[Supabase Dashboard](https://supabase.com/dashboard)**.
2. Select your existing project (or create a new project).
3. In the left navigation, go to **Project Settings** (gear icon) &rarr; **Database**.
4. Scroll down to the **Connection String** panel and click the **URI** tab.
5. Under **Connection Pooling**, choose:
   - **Mode**: `Transaction`
   - **Port**: `6543`
6. Copy the connection URI:
   ```text
   postgresql://postgres.[PROJECT-REF]:[YOUR-PASSWORD]@aws-0-[REGION].pooler.supabase.com:6543/postgres?sslmode=require
   ```
7. Replace `[YOUR-PASSWORD]` with your actual Supabase database password.

---

## 3. Phase 2: One-Command Data Migration

You can migrate your existing local settings, exchange rates, holdings, transactions, dividends, and net worth snapshots to Supabase with one command:

```powershell
.\.venv\Scripts\python.exe scripts/migrate_to_supabase.py --url "YOUR_SUPABASE_CONNECTION_URI"
```

The migration tool will:
1. Connect to Supabase via encrypted SSL.
2. Provision all required PostgreSQL schemas (`settings`, `holdings`, `transactions`, `fx_rates`, `portfolio_snapshots`, `dividends`, `benchmark_cache`).
3. Safely copy every record from your local SQLite database (`data/sveninvest.db`).
4. Re-align PostgreSQL primary key sequences (`SERIAL`).

---

## 4. Phase 3: Deploy to Vercel

### Option A: Import via GitHub (Recommended)

1. Commit and push your code to GitHub:
   ```bash
   git add .
   git commit -m "Configure Vercel serverless deployment and Supabase database"
   git push origin main
   ```
2. In **[Vercel Dashboard](https://vercel.com/dashboard)**, click **Add New... &rarr; Project**.
3. Import your GitHub repository.
4. Under **Environment Variables**, add:
   - **`DATABASE_URL`**: Your Supabase connection string (from Phase 1).
   - **`ADMIN_PASSWORD`**: *(Optional)* Set a password to protect your dashboard with HTTP Basic Auth.
   - **`CRON_SECRET`**: *(Recommended)* Generate a random key (e.g. `openssl rand -hex 16`) to secure background cron runs.
5. Click **Deploy**. Vercel will install dependencies, bundle the static assets and templates, and launch your serverless app.

### Option B: Deploy via Vercel CLI

```bash
npm install -g vercel
vercel login
vercel --prod
```

When prompted, configure the environment variables (`DATABASE_URL`, `ADMIN_PASSWORD`, `CRON_SECRET`) in the Vercel Dashboard project settings.

---

## 5. Phase 4: Automated Background Auto-Sync

The repository includes a pre-configured `vercel.json` file with native Vercel Cron support:

```json
{
  "functions": {
    "api/index.py": {
      "maxDuration": 60,
      "includeFiles": "app/**"
    }
  },
  "rewrites": [
    {
      "source": "/(.*)",
      "destination": "/api/index.py"
    }
  ],
  "crons": [
    {
      "path": "/api/cron/sync",
      "schedule": "0 */6 * * *"
    }
  ]
}
```

- **Execution**: Vercel invokes `GET /api/cron/sync` automatically every 6 hours.
- **Security**: When `CRON_SECRET` is set in Vercel environment variables, Vercel automatically passes `Authorization: Bearer <CRON_SECRET>` with each request.
- **Manual Trigger**: You can still trigger an instant sync anytime by clicking **Sync Now** under the **Settings** view in your dashboard.

---

## 6. Phase 5: Verification & Day-to-Day Operations

- **Health Check**:
  ```bash
  curl https://your-project.vercel.app/health
  ```
  Returns: `{"status": "ok", "app": "SvenInvest"}`.
- **Access Your Live Dashboard**: Open `https://your-project.vercel.app` in your browser.
- **Dual-Mode Local Development**:
  - Running `.\run.bat` on your PC will continue using local SQLite (`data/sveninvest.db`) when `DATABASE_URL` is not set.
  - If you set `DATABASE_URL` locally, your local PC will query and sync with your live Supabase database!
- **Retiring the GCP VM**: Once you verify your Vercel URL, you can safely shut down or delete your Google Cloud VM (`sveninvest-server`).

# SvenInvest: Vercel + Turso Cloud Migration Manual

This guide walks you through migrating **SvenInvest** from a stateful VM to a **100% serverless, zero-maintenance architecture** on **Vercel** backed by **Turso Cloud SQLite**.

---

## 1. Why Turso is the Ideal Choice

- **500 Databases Free**: Turso's Starter plan includes up to **500 databases**, 9 GB total storage, and 1 billion row reads/month. You will never run into project caps when building future apps.
- **100% Native SQLite Compatibility**: Built on LibSQL (the open-source fork of SQLite). SvenInvest runs on Turso with exact native SQLite performance and syntax.
- **Serverless & Edge Ready**: Connects over HTTP pipeline protocol, perfectly suited for Vercel's ephemeral serverless functions.

---

## 2. Step 1: Create Your Turso Database (2 Minutes)

1. Go to **[https://turso.tech](https://turso.tech)** and click **Start for Free** (Sign in with your GitHub account).
2. Click **Create Database**:
   - **Name**: e.g. `sveninvest`
   - **Location**: Choose your preferred region (e.g. Frankfurt / `fra`, London / `lhr`, etc.).
3. Once created, copy your **Database URL**:
   ```text
   libsql://sveninvest-yourusername.turso.io
   ```
4. Click **Create Token** (or run `turso db tokens create sveninvest` if using the CLI) and copy the **Auth Token** (JWT string starting with `eyJ...`).

---

## 3. Step 2: Migrate Your Local Data to Turso

Run the migration script to upload your existing local settings, exchange rates, holdings, transactions, dividends, and snapshots into Turso:

```powershell
.\.venv\Scripts\python.exe scripts/migrate_to_turso.py --url "libsql://sveninvest-yourusername.turso.io" --token "YOUR_TURSO_AUTH_TOKEN"
```

The script will automatically:
1. Connect to your Turso cloud database.
2. Initialize all tables (`settings`, `holdings`, `transactions`, `fx_rates`, `portfolio_snapshots`, `dividends`, `benchmark_cache`).
3. Migrate all data from `data/sveninvest.db` to Turso without data loss.

---

## 4. Step 3: Deploy to Vercel

### Option A: Import via GitHub (Recommended)

1. Commit and push your code to GitHub:
   ```bash
   git add .
   git commit -m "Configure Vercel serverless deployment and Turso database"
   git push origin main
   ```
2. In the **[Vercel Dashboard](https://vercel.com/dashboard)**, click **Add New... &rarr; Project**.
3. Import your GitHub repository.
4. Under **Environment Variables**, add:
   - **`TURSO_DATABASE_URL`**: `libsql://sveninvest-yourusername.turso.io`
   - **`TURSO_AUTH_TOKEN`**: Your Turso Auth Token (`eyJ...`)
   - **`ADMIN_PASSWORD`**: *(Optional)* Set a password to protect your dashboard with HTTP Basic Auth.
   - **`CRON_SECRET`**: *(Recommended)* Any random key to secure scheduled auto-sync cron runs.
5. Click **Deploy**. Vercel will install dependencies, bundle assets, and launch your serverless app.

### Option B: Deploy via Vercel CLI

```bash
npm install -g vercel
vercel login
vercel --prod
```

Configure the environment variables in the Vercel dashboard project settings.

---

## 5. Step 4: Scheduled Background Auto-Sync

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

- **Execution**: Vercel automatically invokes `GET /api/cron/sync` every 6 hours.
- **Security**: When `CRON_SECRET` is set in Vercel environment variables, Vercel automatically passes `Authorization: Bearer <CRON_SECRET>` with each request.
- **Manual Trigger**: You can still trigger an instant sync anytime by clicking **Sync Now** under the **Settings** view in your dashboard.

---

## 6. Step 5: Verification & Day-to-Day Operations

- **Health Check**: Visit `https://your-app.vercel.app/health` &rarr; Returns `{"status": "ok", "app": "SvenInvest"}`.
- **Live Dashboard**: Open `https://your-app.vercel.app` in your browser.
- **Dual-Mode Local Development**:
  - Running `.\run.bat` on your PC will continue using local SQLite (`data/sveninvest.db`) when `TURSO_DATABASE_URL` is not set.
  - If you set `TURSO_DATABASE_URL` and `TURSO_AUTH_TOKEN` locally, your local PC will query and sync directly with your live Turso cloud database!
- **Retiring the GCP VM**: Once your Vercel URL is live and verified, you can safely shut down or delete your Google Cloud VM (`sveninvest-server`).

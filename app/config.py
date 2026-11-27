import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
IS_VERCEL = bool(os.environ.get("VERCEL"))

# On Vercel, the filesystem is read-only except /tmp
if IS_VERCEL and not os.environ.get("DATA_DIR"):
    DATA_DIR = Path("/tmp/data")
else:
    DATA_DIR = Path(os.environ.get("DATA_DIR", BASE_DIR / "data"))

try:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
except OSError:
    pass

DATABASE_URL = os.environ.get("DATABASE_URL") or os.environ.get("SUPABASE_DB_URL")
TURSO_DATABASE_URL = os.environ.get("TURSO_DATABASE_URL")
TURSO_AUTH_TOKEN = os.environ.get("TURSO_AUTH_TOKEN")

# Auto-detect Turso formatted URLs inside DATABASE_URL
if DATABASE_URL and (DATABASE_URL.startswith("libsql://") or "turso.io" in DATABASE_URL):
    if not TURSO_DATABASE_URL:
        TURSO_DATABASE_URL = DATABASE_URL
    if not TURSO_AUTH_TOKEN and "authToken=" in DATABASE_URL:
        import urllib.parse
        parsed = urllib.parse.urlparse(DATABASE_URL)
        qs = urllib.parse.parse_qs(parsed.query)
        if "authToken" in qs:
            TURSO_AUTH_TOKEN = qs["authToken"][0]

DB_PATH = DATA_DIR / ("sveninvest_test.db" if os.environ.get("TESTING") == "1" else "sveninvest.db")
DEFAULT_BASE_CURRENCY = "EUR"
SUPPORTED_CURRENCIES = ["EUR", "USD", "GBP", "CHF"]

BITPANDA_API_URL = "https://api.bitpanda.com/v1"
BITPANDA_PUBLIC_API_URL = "https://api.public.bitpanda.com/v1"
IBKR_FLEX_SEND_URL = "https://ndcdyn.interactivebrokers.com/AccountManagement/FlexWebService/SendRequest"
IBKR_FLEX_GET_URL = "https://ndcdyn.interactivebrokers.com/AccountManagement/FlexWebService/GetStatement"
FRANKFURTER_API_URL = "https://api.frankfurter.dev/v1/latest"

import logging
from pathlib import Path
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles

from app.database import init_db
from app.routers import portfolio, transactions, integrations, settings, dividends, benchmarks, history
from app.services.market_data import update_fx_rates
from app.services.scheduler import start_auto_sync_scheduler

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
)
logger = logging.getLogger("sveninvest")

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup: Initialize DB and initial FX rates
    logger.info("Initializing SvenInvest database...")
    init_db()
    try:
        await update_fx_rates()
    except Exception as e:
        logger.warning(f"Startup FX rates refresh notice: {e}")

    # Launch background auto-sync loop if not running tests and not on Vercel
    if os.environ.get("TESTING") != "1" and not os.environ.get("VERCEL"):
        import asyncio
        asyncio.create_task(start_auto_sync_scheduler())

    yield
    logger.info("Shutting down SvenInvest...")


import os
import base64
import secrets
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import Response

class OptionalAuthMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request, call_next):
        admin_pass = os.environ.get("ADMIN_PASSWORD")
        if not admin_pass:
            return await call_next(request)
        
        # Whitelist health checks and authenticated cron sync
        if request.url.path == "/health":
            return await call_next(request)

        if request.url.path == "/api/cron/sync":
            cron_secret = os.environ.get("CRON_SECRET")
            auth_header = request.headers.get("Authorization", "")
            if (cron_secret and auth_header == f"Bearer {cron_secret}") or not admin_pass:
                return await call_next(request)

        admin_user = os.environ.get("ADMIN_USERNAME", "admin")
        auth_header = request.headers.get("Authorization")
        if auth_header and auth_header.startswith("Basic "):
            try:
                encoded = auth_header.split(" ", 1)[1]
                decoded = base64.b64decode(encoded).decode("utf-8")
                username, _, password = decoded.partition(":")
                if secrets.compare_digest(username, admin_user) and secrets.compare_digest(password, admin_pass):
                    return await call_next(request)
            except Exception:
                pass

        return Response(
            status_code=401,
            headers={"WWW-Authenticate": 'Basic realm="SvenInvest"'},
            content="Authentication Required"
        )

app = FastAPI(
    title="SvenInvest",
    description="Investment tracking application integrating Bitpanda and Interactive Brokers",
    version="1.0.0",
    lifespan=lifespan
)
app.add_middleware(OptionalAuthMiddleware)


# Static and Templates paths
BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"
TEMPLATES_DIR = BASE_DIR / "templates"

app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

# Include API Routers
app.include_router(portfolio.router)
app.include_router(transactions.router)
app.include_router(integrations.router)
app.include_router(settings.router)
app.include_router(dividends.router)
app.include_router(benchmarks.router)
app.include_router(history.router)

@app.get("/", response_class=HTMLResponse)
async def serve_dashboard():
    index_file = TEMPLATES_DIR / "index.html"
    return HTMLResponse(content=index_file.read_text(encoding="utf-8"))

@app.get("/health")
async def health():
    return {"status": "ok", "app": "SvenInvest"}

@app.get("/api/cron/sync")
async def cron_sync(request: Request):
    cron_secret = os.environ.get("CRON_SECRET")
    if cron_secret:
        auth_header = request.headers.get("Authorization", "")
        if auth_header != f"Bearer {cron_secret}":
            raise HTTPException(status_code=401, detail="Unauthorized cron request")
            
    from app.services.scheduler import run_auto_sync_job
    return await run_auto_sync_job()

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app.main:app", host="127.0.0.1", port=8000, reload=True)

import asyncio
import logging
from datetime import datetime, timedelta
from app.database import get_setting, set_setting
from app.services.market_data import update_fx_rates
from app.services.bitpanda import sync_bitpanda
from app.services.ibkr import sync_ibkr_flex
from app.services.dividends import refresh_portfolio_dividends
from app.services.portfolio import take_portfolio_snapshot

logger = logging.getLogger(__name__)

# Global flag to track background runner
_SCHEDULER_RUNNING = False

async def run_auto_sync_job() -> dict:
    """Execute full automated sync cycle across all configured brokers, FX rates, dividends, and snapshots."""
    logger.info("Starting scheduled auto-sync job...")
    now = datetime.now().isoformat()
    results = []

    try:
        # 1. Update FX Rates
        fx_rates = await update_fx_rates()
        results.append("ECB FX rates updated")

        # 2. Sync Bitpanda if configured
        bp_key = get_setting("bitpanda_api_key")
        if bp_key:
            bp_res = await sync_bitpanda(bp_key, fx_rates)
            if bp_res.get("success"):
                results.append(f"Bitpanda: {bp_res.get('message', 'Synced')}")
            else:
                results.append(f"Bitpanda notice: {bp_res.get('message')}")
        else:
            results.append("Bitpanda: Not configured")

        # 3. Sync IBKR if configured
        ibkr_token = get_setting("ibkr_flex_token")
        ibkr_query_id = get_setting("ibkr_flex_query_id")
        if ibkr_token and ibkr_query_id:
            ibkr_res = await sync_ibkr_flex(ibkr_token, ibkr_query_id, fx_rates)
            if ibkr_res.get("success"):
                results.append(f"IBKR: {ibkr_res.get('message', 'Synced')}")
            else:
                results.append(f"IBKR notice: {ibkr_res.get('message')}")
        else:
            results.append("IBKR: Not configured")

        # 4. Refresh Dividends
        try:
            div_res = await refresh_portfolio_dividends()
            results.append(f"Dividends: {div_res.get('count', 0)} holdings refreshed")
        except Exception as e:
            logger.warning(f"Auto-sync dividends notice: {e}")

        # 5. Record Snapshot
        snap_created = take_portfolio_snapshot(force=True)
        if snap_created:
            results.append("Portfolio snapshot recorded")

        summary_msg = " | ".join(results)
        set_setting("last_auto_sync", now)
        set_setting("last_auto_sync_status", "Success")
        set_setting("last_auto_sync_details", summary_msg)
        set_setting("last_auto_sync_error", "")
        logger.info(f"Scheduled auto-sync finished: {summary_msg}")

        return {
            "success": True,
            "timestamp": now,
            "message": summary_msg
        }

    except Exception as e:
        err_msg = str(e)
        logger.error(f"Scheduled auto-sync error: {err_msg}")
        set_setting("last_auto_sync", now)
        set_setting("last_auto_sync_status", "Error")
        set_setting("last_auto_sync_error", err_msg)
        return {
            "success": False,
            "timestamp": now,
            "error": err_msg
        }

async def start_auto_sync_scheduler():
    """Background task polling loop for scheduled synchronization."""
    global _SCHEDULER_RUNNING
    if _SCHEDULER_RUNNING:
        return
    _SCHEDULER_RUNNING = True
    logger.info("Initializing SvenInvest Auto-Sync Scheduler...")

    # Wait 15 seconds after app startup before initial check
    await asyncio.sleep(15)

    while True:
        try:
            enabled_str = get_setting("auto_sync_enabled", "true")
            enabled = (enabled_str.lower() == "true")
            interval_hours = int(get_setting("auto_sync_interval_hours", "6"))
            if interval_hours < 1:
                interval_hours = 6

            if enabled:
                last_sync_str = get_setting("last_auto_sync")
                should_run = False

                if not last_sync_str:
                    should_run = True
                else:
                    try:
                        last_dt = datetime.fromisoformat(last_sync_str)
                        if (datetime.now() - last_dt) >= timedelta(hours=interval_hours):
                            should_run = True
                    except Exception:
                        should_run = True

                if should_run:
                    await run_auto_sync_job()

        except Exception as e:
            logger.error(f"Scheduler loop error: {e}")

        # Poll every 60 seconds
        await asyncio.sleep(60)

def get_auto_sync_info() -> dict:
    """Return current configuration and next scheduled run."""
    enabled_str = get_setting("auto_sync_enabled", "true")
    enabled = (enabled_str.lower() == "true")
    interval_hours = int(get_setting("auto_sync_interval_hours", "6"))
    last_sync = get_setting("last_auto_sync")
    status = get_setting("last_auto_sync_status", "Never run")
    details = get_setting("last_auto_sync_details", "")
    err = get_setting("last_auto_sync_error", "")

    next_sync = ""
    if enabled and last_sync:
        try:
            last_dt = datetime.fromisoformat(last_sync)
            next_dt = last_dt + timedelta(hours=interval_hours)
            next_sync = next_dt.strftime("%Y-%m-%d %H:%M")
        except Exception:
            next_sync = "Soon"
    elif enabled and not last_sync:
        next_sync = "Within 1 minute"

    return {
        "enabled": enabled,
        "interval_hours": interval_hours,
        "last_sync": last_sync,
        "next_sync": next_sync,
        "status": status,
        "details": details,
        "error": err
    }

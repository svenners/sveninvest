from fastapi import APIRouter, Query, Response
from app.services.history import (
    get_historical_net_worth,
    get_performance_reports,
    export_snapshots_csv
)
from app.services.portfolio import take_portfolio_snapshot

router = APIRouter(prefix="/api/history", tags=["history"])

@router.get("/net-worth")
async def get_history_net_worth(
    timeframe: str = Query("ALL", description="Timeframe filter (1W, 1M, 3M, 6M, 1Y, YTD, ALL)")
):
    """Retrieve historical net worth curve, cost basis, and milestones."""
    return get_historical_net_worth(timeframe=timeframe)

@router.get("/reports")
async def get_reports():
    """Retrieve monthly and annual investment performance reports."""
    return get_performance_reports()

@router.post("/snapshot")
async def trigger_snapshot():
    """Manually record a new portfolio net worth snapshot."""
    created = take_portfolio_snapshot(force=True)
    return {
        "success": created,
        "message": "Portfolio snapshot recorded successfully." if created else "Failed to record snapshot."
    }

@router.get("/export-csv")
async def download_snapshots_csv():
    """Download entire historical snapshots ledger as a CSV spreadsheet."""
    csv_content = export_snapshots_csv()
    return Response(
        content=csv_content,
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=sveninvest_snapshots.csv"}
    )

from fastapi import APIRouter
from app.services.dividends import (
    refresh_portfolio_dividends,
    get_dividend_summary_data
)

router = APIRouter(prefix="/api/dividends", tags=["dividends"])

@router.get("/summary")
async def get_dividends_summary():
    data = get_dividend_summary_data()
    # If no dividend records have been fetched yet, auto-refresh once
    if data["summary"]["paying_positions_count"] == 0:
        await refresh_portfolio_dividends()
        data = get_dividend_summary_data()
    return data

@router.post("/refresh")
async def trigger_refresh_dividends():
    res = await refresh_portfolio_dividends()
    summary = get_dividend_summary_data()
    return {
        "success": True,
        "message": res["message"],
        "data": summary
    }

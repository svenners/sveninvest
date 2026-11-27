from fastapi import APIRouter, Query
from app.services.benchmarks import get_benchmark_comparison_data

router = APIRouter(prefix="/api/benchmarks", tags=["benchmarks"])

@router.get("")
async def get_benchmarks(
    timeframe: str = Query("1M", description="Comparison timeframe (1M, 3M, 6M, 1Y, YTD, ALL)")
):
    return await get_benchmark_comparison_data(timeframe=timeframe)

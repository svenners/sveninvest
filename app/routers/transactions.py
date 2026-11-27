from fastapi import APIRouter, HTTPException, Query
from typing import Optional
from app.database import get_db
from app.models import TransactionModel

router = APIRouter(prefix="/api/transactions", tags=["transactions"])

@router.get("")
async def list_transactions(
    broker: Optional[str] = Query(None),
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0)
):
    with get_db() as conn:
        cursor = conn.cursor()
        query = "SELECT * FROM transactions"
        params = []
        if broker and broker != "all":
            query += " WHERE broker = ?"
            params.append(broker.lower())
        query += " ORDER BY timestamp DESC LIMIT ? OFFSET ?"
        params.extend([limit, offset])
        
        cursor.execute(query, params)
        rows = cursor.fetchall()
        
        count_query = "SELECT COUNT(*) as count FROM transactions"
        count_params = []
        if broker and broker != "all":
            count_query += " WHERE broker = ?"
            count_params.append(broker.lower())
        cursor.execute(count_query, count_params)
        total_count = cursor.fetchone()["count"]

        items = []
        for r in rows:
            items.append({
                "id": r["id"],
                "external_id": r["external_id"],
                "broker": r["broker"],
                "timestamp": r["timestamp"],
                "type": r["type"],
                "symbol": r["symbol"],
                "name": r["name"],
                "asset_class": r["asset_class"],
                "quantity": float(r["quantity"] or 0),
                "price": float(r["price"] or 0),
                "price_currency": r["price_currency"],
                "total_amount": float(r["total_amount"] or 0),
                "fee": float(r["fee"] or 0),
                "fee_currency": r["fee_currency"],
                "realized_pnl_eur": float(r["realized_pnl_eur"] or 0),
                "notes": r["notes"]
            })

    return {
        "items": items,
        "total": total_count,
        "limit": limit,
        "offset": offset
    }

@router.delete("/{tx_id}")
async def delete_transaction(tx_id: int):
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute("DELETE FROM transactions WHERE id = ?", (tx_id,))
        if cursor.rowcount == 0:
            raise HTTPException(status_code=404, detail="Transaction not found")
        conn.commit()
    return {"success": True, "message": "Transaction deleted"}

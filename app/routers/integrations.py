from fastapi import APIRouter, UploadFile, File, HTTPException
from app.database import get_setting, set_setting
from app.models import BitpandaCredentials, IBKRCredentials
from app.services.security import mask_token
from app.services.market_data import update_fx_rates
from app.services.bitpanda import (
    test_bitpanda_connection,
    sync_bitpanda,
    parse_bitpanda_csv
)
from app.services.ibkr import (
    test_ibkr_flex_connection,
    sync_ibkr_flex,
    parse_ibkr_csv
)

router = APIRouter(prefix="/api/integrations", tags=["integrations"])

@router.get("/status")
async def get_integrations_status():
    bp_key = get_setting("bitpanda_api_key", "")
    ibkr_token = get_setting("ibkr_flex_token", "")
    ibkr_query_id = get_setting("ibkr_flex_query_id", "")
    
    return {
        "bitpanda": {
            "configured": bool(bp_key),
            "masked_key": mask_token(bp_key),
            "last_sync": get_setting("last_bitpanda_sync")
        },
        "ibkr": {
            "configured": bool(ibkr_token and ibkr_query_id),
            "masked_token": mask_token(ibkr_token),
            "query_id": ibkr_query_id,
            "last_sync": get_setting("last_ibkr_sync")
        }
    }

# --- Bitpanda Endpoints ---

@router.post("/bitpanda/test")
async def test_bitpanda(creds: BitpandaCredentials):
    res = await test_bitpanda_connection(creds.api_key)
    return res

@router.post("/bitpanda/save")
async def save_bitpanda(creds: BitpandaCredentials):
    set_setting("bitpanda_api_key", creds.api_key.strip())
    return {"success": True, "message": "Bitpanda API key saved securely."}

@router.post("/bitpanda/sync")
async def sync_bitpanda_endpoint():
    api_key = get_setting("bitpanda_api_key")
    if not api_key:
        raise HTTPException(status_code=400, detail="Bitpanda API key has not been configured.")
    fx_rates = await update_fx_rates()
    res = await sync_bitpanda(api_key, fx_rates)
    return res

@router.post("/bitpanda/upload-csv")
async def upload_bitpanda_csv(file: UploadFile = File(...)):
    try:
        content = (await file.read()).decode("utf-8-sig", errors="replace")
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Failed to read file: {e}")
    
    fx_rates = await update_fx_rates()
    res = parse_bitpanda_csv(content, fx_rates)
    return res

# --- IBKR Endpoints ---

@router.post("/ibkr/test")
async def test_ibkr(creds: IBKRCredentials):
    res = await test_ibkr_flex_connection(creds.token, creds.query_id)
    return res

@router.post("/ibkr/save")
async def save_ibkr(creds: IBKRCredentials):
    set_setting("ibkr_flex_token", creds.token.strip())
    set_setting("ibkr_flex_query_id", creds.query_id.strip())
    return {"success": True, "message": "Interactive Brokers Flex credentials saved."}

@router.post("/ibkr/sync")
async def sync_ibkr_endpoint():
    token = get_setting("ibkr_flex_token")
    query_id = get_setting("ibkr_flex_query_id")
    if not token or not query_id:
        raise HTTPException(status_code=400, detail="IBKR Flex Token and Query ID must be configured.")
    fx_rates = await update_fx_rates()
    res = await sync_ibkr_flex(token, query_id, fx_rates)
    return res

@router.post("/ibkr/upload-csv")
async def upload_ibkr_csv(file: UploadFile = File(...)):
    try:
        content = (await file.read()).decode("utf-8-sig", errors="replace")
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Failed to read file: {e}")
    
    fx_rates = await update_fx_rates()
    res = parse_ibkr_csv(content, fx_rates)
    return res

# --- Global Sync ---

@router.post("/sync-all")
async def sync_all():
    fx_rates = await update_fx_rates()
    results = {}
    
    bp_key = get_setting("bitpanda_api_key")
    if bp_key:
        results["bitpanda"] = await sync_bitpanda(bp_key, fx_rates)
    else:
        results["bitpanda"] = {"success": False, "message": "Bitpanda API key not configured."}
        
    ibkr_token = get_setting("ibkr_flex_token")
    ibkr_query_id = get_setting("ibkr_flex_query_id")
    if ibkr_token and ibkr_query_id:
        results["ibkr"] = await sync_ibkr_flex(ibkr_token, ibkr_query_id, fx_rates)
    else:
        results["ibkr"] = {"success": False, "message": "IBKR Flex credentials not configured."}
        
    return results

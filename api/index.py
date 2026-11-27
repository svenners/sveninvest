import sys
import json
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from app.main import app as fastapi_app

async def app(scope, receive, send):
    if scope["type"] == "http":
        path = scope.get("path", "")
        # Diagnostic route to see exactly what Vercel passes
        if path.endswith("/debug") or "debug" in path:
            headers = {k.decode("latin1"): v.decode("latin1") for k, v in scope.get("headers", [])}
            body = json.dumps({
                "scope_path": scope.get("path"),
                "scope_raw_path": scope.get("raw_path", b"").decode("latin1"),
                "headers": headers
            }, indent=2).encode("utf-8")
            
            await send({
                "type": "http.response.start",
                "status": 200,
                "headers": [
                    [b"content-type", b"application/json"],
                    [b"content-length", str(len(body)).encode("utf-8")]
                ]
            })
            await send({
                "type": "http.response.body",
                "body": body
            })
            return

    await fastapi_app(scope, receive, send)

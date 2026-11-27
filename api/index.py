import sys
from pathlib import Path

# Ensure root directory is on Python search path
ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from app.main import app as fastapi_app

class VercelPathNormalizer:
    """
    ASGI middleware for Vercel Serverless Functions.
    Resolves rewritten paths (e.g. /api/index.py) back to the original client URL
    via Vercel headers (x-forwarded-uri / x-matched-path).
    """
    def __init__(self, asgi_app):
        self.asgi_app = asgi_app

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http":
            path = scope.get("path", "")
            headers = dict(scope.get("headers", []))

            # Extract actual requested path from Vercel headers if rewritten
            forwarded = headers.get(b"x-forwarded-uri", b"").decode("utf-8")
            if not forwarded:
                forwarded = headers.get(b"x-matched-path", b"").decode("utf-8")

            if forwarded:
                if "?" in forwarded:
                    forwarded, _, qs = forwarded.partition("?")
                    if qs and not scope.get("query_string"):
                        scope["query_string"] = qs.encode("utf-8")
                scope["path"] = forwarded
            elif path in ("/api/index.py", "/api/index", "/api"):
                scope["path"] = "/"
            elif path.startswith("/api/index.py/"):
                scope["path"] = path[len("/api/index.py"):]
            elif path.startswith("/api/index/"):
                scope["path"] = path[len("/api/index"):]

        await self.asgi_app(scope, receive, send)

# Expose normalized ASGI application for Vercel
app = VercelPathNormalizer(fastapi_app)

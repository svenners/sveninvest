def mask_token(token: str) -> str:
    """Returns a masked version of a token for UI display."""
    if not token:
        return ""
    if len(token) <= 8:
        return "••••" + token[-2:] if len(token) > 2 else "••••"
    return token[:4] + "••••••••" + token[-4:]

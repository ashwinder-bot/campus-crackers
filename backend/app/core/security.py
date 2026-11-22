import secrets

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBasic, HTTPBasicCredentials

from app.core.config import Settings, get_settings

_basic = HTTPBasic(auto_error=False)


def require_admin(
    creds: HTTPBasicCredentials | None = Depends(_basic),
    settings: Settings = Depends(get_settings),
) -> str:
    """HTTP Basic admin gate. Disabled entirely when ADMIN_PASSWORD is unset."""
    if not settings.admin_password:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "Admin access is not configured.")
    ok = creds is not None and (
        secrets.compare_digest(creds.username.encode(), settings.admin_username.encode())
        & secrets.compare_digest(creds.password.encode(), settings.admin_password.encode())
    )
    if not ok:
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED,
            "Invalid admin credentials.",
            headers={"WWW-Authenticate": "Basic"},
        )
    return creds.username

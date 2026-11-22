from fastapi import APIRouter, Depends

from app.core.security import require_admin

router = APIRouter(prefix="/admin", tags=["admin"])


@router.get("/verify")
def verify(user: str = Depends(require_admin)):
    """Lets the admin UI check credentials before showing management controls."""
    return {"ok": True, "user": user}

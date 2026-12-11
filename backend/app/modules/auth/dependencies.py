from datetime import datetime, timezone

from fastapi import Depends, HTTPException, Request
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.session import get_session
from app.modules.auth.models import LoginSession, User
from app.modules.auth.permissions import PERMISSIONS
from app.modules.auth.security import token_hash


def csrf_guard(request: Request):
    if (
        request.headers.get("origin") not in settings.cors_origins
        or request.headers.get("x-requested-with") != "Apcotex"
    ):
        raise HTTPException(403, "Request origin or CSRF header rejected")


def current_user(request: Request, db: Session = Depends(get_session)) -> User:
    token = request.cookies.get("apcotex_session", "")
    session = db.get(LoginSession, token_hash(token)) if token else None
    if not session:
        raise HTTPException(401, "Authentication required")
    expiry = (
        session.expires_at.replace(tzinfo=timezone.utc)
        if session.expires_at.tzinfo is None
        else session.expires_at
    )
    user = db.get(User, session.user_id)
    if expiry <= datetime.now(timezone.utc) or not user or not user.active:
        raise HTTPException(401, "Session expired or revoked")
    return user


def require(permission: str):
    def authorized(user: User = Depends(current_user)) -> User:
        if permission not in PERMISSIONS.get(user.role, set()):
            raise HTTPException(403, "Permission denied")
        return user

    return authorized

import secrets
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.session import get_session
from app.modules.auth.dependencies import csrf_guard, current_user, require
from app.modules.auth.models import LoginSession, User
from app.modules.auth.permissions import PERMISSIONS
from app.modules.auth.schemas import CreateUser, Login, UpdateUser
from app.modules.auth.security import hash_password, token_hash, verify_password

router = APIRouter(tags=["authentication"])
# Equal-cost password verification for unknown accounts; no default account is created.
DUMMY_HASH = hash_password(secrets.token_urlsafe(32))
admin_user = require("settings")


def public_user(user: User):
    return {
        "id": user.id,
        "username": user.username,
        "role": user.role,
        "active": user.active,
        "permissions": sorted(PERMISSIONS[user.role]),
    }


@router.post("/auth/login", dependencies=[Depends(csrf_guard)])
def login(body: Login, response: Response, request: Request, db: Session = Depends(get_session)):
    user = db.scalar(select(User).where(User.username == body.username).with_for_update())
    now = datetime.now(timezone.utc)
    valid = verify_password(body.password, user.password_hash if user else DUMMY_HASH)
    locked = user and user.locked_until and user.locked_until.replace(tzinfo=timezone.utc) > now
    if not user or not valid or not user.active or locked:
        if user and not locked:
            user.failures += 1
            if user.failures >= 5:
                user.locked_until = now + timedelta(minutes=15)
                user.failures = 0
            db.commit()
        raise HTTPException(401, "Invalid credentials or account temporarily unavailable")
    user.failures = 0
    user.locked_until = None
    old = request.cookies.get("apcotex_session")
    if old:
        db.execute(delete(LoginSession).where(LoginSession.token_hash == token_hash(old)))
    db.execute(delete(LoginSession).where(LoginSession.expires_at <= now))
    token = secrets.token_urlsafe(32)
    db.add(
        LoginSession(
            token_hash=token_hash(token),
            user_id=user.id,
            expires_at=now + timedelta(seconds=settings.session_seconds),
        )
    )
    db.commit()
    response.set_cookie(
        "apcotex_session",
        token,
        httponly=True,
        secure=settings.app_env != "development",
        samesite="strict",
        max_age=settings.session_seconds,
        path="/api",
    )
    response.headers["Cache-Control"] = "no-store"
    return public_user(user)


@router.get("/auth/me")
def me(response: Response, user: User = Depends(current_user)):
    response.headers["Cache-Control"] = "no-store"
    return public_user(user)


@router.post("/auth/logout", dependencies=[Depends(csrf_guard)])
def logout(request: Request, response: Response, db: Session = Depends(get_session)):
    db.execute(
        delete(LoginSession).where(
            LoginSession.token_hash == token_hash(request.cookies.get("apcotex_session", ""))
        )
    )
    db.commit()
    response.delete_cookie(
        "apcotex_session",
        path="/api",
        secure=settings.app_env != "development",
        httponly=True,
        samesite="strict",
    )
    return {"ok": True}


@router.get("/access/{permission}")
def access(permission: str, user: User = Depends(current_user)):
    if permission not in PERMISSIONS[user.role]:
        raise HTTPException(403, "Permission denied")
    return {"allowed": True}


@router.get("/users")
def users(db: Session = Depends(get_session), _user: User = Depends(admin_user)):
    return [public_user(u) for u in db.scalars(select(User).order_by(User.username))]


@router.post("/users", status_code=201, dependencies=[Depends(csrf_guard)])
def create_user(
    body: CreateUser, db: Session = Depends(get_session), _user: User = Depends(admin_user)
):
    user = User(username=body.username, role=body.role, password_hash=hash_password(body.password))
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Username already exists") from None
    return public_user(user)


@router.patch("/users/{user_id}", dependencies=[Depends(csrf_guard)])
def update_user(
    user_id: str,
    body: UpdateUser,
    db: Session = Depends(get_session),
    actor: User = Depends(admin_user),
):
    if user_id == actor.id:
        raise HTTPException(403, "Use another administrator to modify your account")
    user = db.get(User, user_id)
    if not user:
        raise HTTPException(404, "User not found")
    user.role, user.active = body.role, body.active
    if body.password:
        user.password_hash = hash_password(body.password)
    db.execute(delete(LoginSession).where(LoginSession.user_id == user_id))
    db.commit()
    return public_user(user)

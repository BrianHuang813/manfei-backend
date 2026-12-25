import uuid
import secrets
from datetime import datetime, timedelta, timezone
from typing import Optional

import httpx
from fastapi import APIRouter, Depends, HTTPException, Response, status, Body, Request
from fastapi.responses import RedirectResponse
from jose import JWTError, jwt
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from urllib.parse import quote, urlencode

from database import get_db
from models import User, UserRole, Transaction
from schemas import Token, UserResponse, TransactionResponse
from config import settings
from main import limiter
from auth import (
    ACCESS_COOKIE,
    REFRESH_COOKIE,
    create_access_token,
    create_refresh_token,
    exchange_line_code_for_token,
    get_line_user_profile,
    get_current_user,
    require_web_client,
    verify_refresh_token
)

router = APIRouter()

STATE_COOKIE = "mf_login"
STATE_MINUTES = 10

COOKIE_OPTIONS = {
    "httponly": True,
    "samesite": "lax",
    "secure": settings.FRONTEND_URL.startswith("https://"),
}


def set_session_cookies(response: Response, user: User) -> None:
    claims = {"sub": str(user.id), "role": user.role.value}
    response.set_cookie(
        ACCESS_COOKIE, create_access_token(claims), path="/api",
        max_age=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60, **COOKIE_OPTIONS,
    )
    response.set_cookie(
        REFRESH_COOKIE, create_refresh_token(claims), path="/api/auth",
        max_age=settings.REFRESH_TOKEN_EXPIRE_DAYS * 86400, **COOKIE_OPTIONS,
    )
    response.headers["Cache-Control"] = "no-store"


def sign(kind: str, expires: timedelta, **claims) -> str:
    """A short-lived token for one step of the sign-in."""
    payload = {**claims, "type": kind, "exp": datetime.now(timezone.utc) + expires}
    return jwt.encode(payload, settings.JWT_SECRET, algorithm=settings.JWT_ALGORITHM)


def unsign(kind: str, token: str) -> Optional[dict]:
    try:
        payload = jwt.decode(token, settings.JWT_SECRET, algorithms=[settings.JWT_ALGORITHM])
    except JWTError:
        return None
    return payload if payload.get("type") == kind else None


def login_error(reason: str) -> RedirectResponse:
    """People see this step in the browser, so send them back to the login page."""
    return RedirectResponse(url=f"{settings.FRONTEND_URL}/login?error={reason}", status_code=302)


async def user_from_refresh_token(token: str, db: AsyncSession) -> User:
    payload = verify_refresh_token(token)
    try:
        user_id = uuid.UUID(payload.get("sub") or "")
    except (ValueError, TypeError, AttributeError):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid refresh token")
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if not user or not user.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found or inactive")
    return user


# Sign-in, with the site proxying /api to this server:
#
#   site/api/auth/line      sets a nonce cookie on the site, goes to LINE
#   here/api/auth/callback  LINE's answer (the address registered with LINE)
#   site/api/auth/complete  checks the nonce, sets the session cookies
#
# The last step has to go through the site: a cookie set from this server's own
# domain would be a third-party one there, which Safari refuses.
#
# Without ?flow=web the tokens go back in the address, as frontends from before
# the cookies expect. Remove that branch and /refresh once none are left.

@router.get("/line")
@limiter.limit("10/minute")
async def line_login_redirect(request: Request, flow: str = "legacy"):
    """Redirect to LINE Login page."""
    nonce = secrets.token_urlsafe(32)
    lifetime = timedelta(minutes=STATE_MINUTES)
    query = urlencode({
        "response_type": "code",
        "client_id": settings.LINE_CHANNEL_ID,
        "redirect_uri": f"{settings.BACKEND_URL}/api/auth/callback",
        "state": sign("login_state", lifetime, nonce=nonce, web=flow == "web"),
        "scope": "profile openid",
    }, quote_via=quote)
    response = RedirectResponse(url=f"{settings.LINE_AUTHORIZE_URL}?{query}")
    response.headers["Cache-Control"] = "no-store"
    if flow == "web":
        response.set_cookie(
            STATE_COOKIE, nonce, path="/api/auth", max_age=STATE_MINUTES * 60, **COOKIE_OPTIONS,
        )
    return response


@router.get("/callback")
@limiter.limit("10/minute")
async def line_callback(
    request: Request,
    code: Optional[str] = None,
    state: Optional[str] = None,
    db: AsyncSession = Depends(get_db)
):
    """Handle LINE OAuth callback."""
    login = unsign("login_state", state or "")
    if not login:
        return login_error("expired")
    if not code:  # the visitor pressed cancel at LINE
        return login_error("cancelled")

    try:
        token_data = await exchange_line_code_for_token(code, f"{settings.BACKEND_URL}/api/auth/callback")
        line_profile = await get_line_user_profile(token_data["access_token"])
        line_user_id = line_profile["userId"]
    except (HTTPException, httpx.HTTPError, KeyError):
        return login_error("login_failed")
    display_name = line_profile.get("displayName", "Unknown User")

    # Find or create user
    result = await db.execute(select(User).where(User.line_user_id == line_user_id))
    user = result.scalar_one_or_none()

    if not user:
        # Create new user with customer role by default
        user = User(
            line_user_id=line_user_id,
            display_name=display_name,
            role=UserRole.customer,
            is_active=True
        )
        db.add(user)
        await db.commit()
        await db.refresh(user)
    elif user.display_name != display_name:
        user.display_name = display_name
        await db.commit()

    if not user.is_active:
        return login_error("inactive")

    if login["web"]:
        ticket = sign("login_ticket", timedelta(minutes=1), sub=str(user.id), nonce=login["nonce"])
        return RedirectResponse(
            url=f"{settings.FRONTEND_URL}/api/auth/complete?ticket={ticket}", status_code=302,
        )

    claims = {"sub": str(user.id), "role": user.role.value}
    query = urlencode({
        "access_token": create_access_token(claims),
        "refresh_token": create_refresh_token(claims),
        "role": user.role.value,
    })
    return RedirectResponse(url=f"{settings.FRONTEND_URL}/auth/callback?{query}", status_code=302)


@router.get("/complete")
async def complete_login(request: Request, ticket: str = "", db: AsyncSession = Depends(get_db)):
    """Turn the ticket into session cookies, in the browser that asked for it."""
    login = unsign("login_ticket", ticket)
    nonce = request.cookies.get(STATE_COOKIE, "")
    if not login or not secrets.compare_digest(login["nonce"].encode(), nonce.encode()):
        return login_error("expired")

    result = await db.execute(select(User).where(User.id == uuid.UUID(login["sub"])))
    user = result.scalar_one_or_none()
    if not user or not user.is_active:
        return login_error("inactive")

    response = RedirectResponse(url=f"{settings.FRONTEND_URL}/auth/callback", status_code=302)
    set_session_cookies(response, user)
    response.delete_cookie(STATE_COOKIE, path="/api/auth", **COOKIE_OPTIONS)
    return response


@router.post("/session", response_model=UserResponse, dependencies=[Depends(require_web_client)])
@limiter.limit("20/minute")
async def renew_session(
    request: Request,
    response: Response,
    refresh_token: Optional[str] = Body(None, embed=True),
    db: AsyncSession = Depends(get_db),
):
    """
    Renew the session cookies. `refresh_token` is for browsers that signed in
    before the cookies and still hold their token in storage.
    """
    token = refresh_token or request.cookies.get(REFRESH_COOKIE)
    if not token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Not authenticated")
    user = await user_from_refresh_token(token, db)
    set_session_cookies(response, user)
    return user


@router.get("/me", response_model=UserResponse)
async def get_current_user_info(
    current_user: User = Depends(get_current_user)
):
    """Get current authenticated user information."""
    return current_user


@router.get("/me/transactions", response_model=list[TransactionResponse])
async def get_my_transactions(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    skip: int = 0,
    limit: int = 100,
):
    """Get the current user's transaction / consumption history."""
    from typing import List
    result = await db.execute(
        select(Transaction)
        .where(
            Transaction.user_id == current_user.id,
            Transaction.deleted_at.is_(None),
        )
        .order_by(Transaction.created_at.desc())
        .offset(skip)
        .limit(limit)
    )
    return result.scalars().all()


@router.post("/refresh", response_model=Token)
@limiter.limit("20/minute")
async def refresh_access_token(
    request: Request,
    refresh_token: str = Body(..., embed=True),
    db: AsyncSession = Depends(get_db)
):
    """Refresh access token using refresh token."""
    user = await user_from_refresh_token(refresh_token, db)
    claims = {"sub": str(user.id), "role": user.role.value}
    return {
        "access_token": create_access_token(claims),
        "refresh_token": create_refresh_token(claims),
        "token_type": "bearer",
    }


@router.post("/logout", dependencies=[Depends(require_web_client)])
async def logout(response: Response):
    """End the session. Works with an expired one too: the cookies must still go."""
    response.delete_cookie(ACCESS_COOKIE, path="/api", **COOKIE_OPTIONS)
    response.delete_cookie(REFRESH_COOKIE, path="/api/auth", **COOKIE_OPTIONS)
    return {"message": "Logged out successfully"}


@router.patch("/me/profile", response_model=UserResponse)
async def update_own_profile(
    payload: dict,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Member endpoint to update their own profile (display_name)."""
    # Refresh user from DB to ensure we have the latest state
    result = await db.execute(select(User).where(User.id == current_user.id))
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=404, detail="使用者不存在")

    # Only allow updating display_name
    if "display_name" in payload and payload["display_name"]:
        user.display_name = payload["display_name"]

    await db.commit()
    await db.refresh(user)
    return user

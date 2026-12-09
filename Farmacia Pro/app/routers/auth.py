import time
from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import (
    create_token,
    get_current_user,
    hash_password,
    verify_password,
)
from app.config import settings
from app.database import get_session
from app.models import AccountLock, User
from app.schemas import LoginRequest, PasswordChange, RefreshRequest, TokenResponse, UserOut
from app.services import (
    REFRESH_TOKEN_DAYS,
    authenticate,
    consume_refresh_token,
    issue_refresh_token,
    record_audit,
    revoke_refresh_token,
)

router = APIRouter(prefix="/api", tags=["auth"])

MAX_LOGIN_ATTEMPTS = 5
LOGIN_LOCK_SECONDS = 300
_login_attempts: dict[str, list[float]] = {}
_login_lock: dict[str, float] = {}


def _set_auth_cookies(response: Response, access: str, refresh: str) -> None:
    common = {
        "httponly": True,
        "samesite": "lax",
        "secure": settings.COOKIE_SECURE,
    }
    response.set_cookie(
        "access_token", access, max_age=settings.TOKEN_EXPIRE_MINUTES * 60, **common
    )
    response.set_cookie(
        "refresh_token",
        refresh,
        max_age=REFRESH_TOKEN_DAYS * 24 * 60 * 60,
        **common,
    )


def _clear_auth_cookies(response: Response) -> None:
    response.delete_cookie("access_token")
    response.delete_cookie("refresh_token")


def _check_login_rate(username: str) -> None:
    now = time.time()
    if _login_lock.get(username, 0) > now:
        raise HTTPException(status_code=429, detail="Conta bloqueada. Tente mais tarde.")
    attempts = [t for t in _login_attempts.get(username, []) if now - t < LOGIN_LOCK_SECONDS]
    _login_attempts[username] = attempts
    if len(attempts) >= MAX_LOGIN_ATTEMPTS:
        _login_lock[username] = now + LOGIN_LOCK_SECONDS
        raise HTTPException(status_code=429, detail="Demasiadas tentativas. Conta bloqueada.")


def _register_login_failure(username: str) -> None:
    _login_attempts.setdefault(username, []).append(time.time())


@router.post("/login", response_model=TokenResponse)
async def api_login(
    data: LoginRequest,
    response: Response,
    session: AsyncSession = Depends(get_session),
):
    now = datetime.now(UTC)
    lock = await session.get(AccountLock, data.username)
    if lock and lock.locked_until and lock.locked_until > now:
        raise HTTPException(status_code=429, detail="Conta bloqueada. Tente mais tarde.")

    user = await authenticate(session, data.username, data.password)
    if user is None:
        if lock is None:
            lock = AccountLock(username=data.username, failed=1)
            session.add(lock)
        else:
            lock.failed += 1
        if lock.failed >= MAX_LOGIN_ATTEMPTS:
            lock.locked_until = now + timedelta(seconds=LOGIN_LOCK_SECONDS)
        await session.commit()
        raise HTTPException(status_code=401, detail="Credenciais inválidas")

    if lock is not None:
        await session.delete(lock)
        await session.commit()

    token = create_token(user)
    refresh = await issue_refresh_token(session, user.id)
    await record_audit(user, "login", "auth", user.id, data.username)
    _set_auth_cookies(response, token, refresh)
    return TokenResponse(
        access_token=token,
        refresh_token=refresh,
        username=user.username,
        nome=user.nome,
        role=user.role,
    )


@router.post("/refresh", response_model=TokenResponse)
async def api_refresh(
    request: Request,
    response: Response,
    data: RefreshRequest | None = None,
    session: AsyncSession = Depends(get_session),
):
    token = data.refresh_token if data and data.refresh_token else request.cookies.get("refresh_token")
    if not token:
        raise HTTPException(status_code=401, detail="Refresh token em falta")
    user = await consume_refresh_token(session, token)
    if user is None:
        _clear_auth_cookies(response)
        raise HTTPException(status_code=401, detail="Refresh token inválido ou expirado")
    new_access = create_token(user)
    new_refresh = await issue_refresh_token(session, user.id)
    _set_auth_cookies(response, new_access, new_refresh)
    return TokenResponse(
        access_token=new_access,
        refresh_token=new_refresh,
        username=user.username,
        nome=user.nome,
        role=user.role,
    )


@router.post("/logout", status_code=204)
async def api_logout(
    request: Request,
    response: Response,
    data: RefreshRequest | None = None,
    session: AsyncSession = Depends(get_session),
):
    token = data.refresh_token if data and data.refresh_token else request.cookies.get("refresh_token")
    if token:
        await revoke_refresh_token(session, token)
    _clear_auth_cookies(response)


@router.get("/me", response_model=UserOut)
async def api_me(user: User = Depends(get_current_user)):
    return user


@router.put("/me/password", status_code=204)
async def api_change_password(
    data: PasswordChange,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(get_current_user),
):
    if not verify_password(data.current_password, user.password_hash):
        raise HTTPException(status_code=400, detail="Palavra-passe atual incorreta")
    user.password_hash = hash_password(data.new_password)
    await session.commit()
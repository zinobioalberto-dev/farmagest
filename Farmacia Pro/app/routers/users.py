from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import require_roles
from app.database import get_session
from app.models import User
from app.schemas import UserCreate, UserOut, UserUpdate
from app.services import (
    create_user,
    delete_user,
    get_user,
    list_users,
    record_audit,
    update_user,
)

router = APIRouter(prefix="/api/users", tags=["users"])


@router.get("", response_model=list[UserOut])
async def api_list_users(
    session: AsyncSession = Depends(get_session),
    _admin: User = Depends(require_roles("admin")),
):
    return await list_users(session)


@router.post("", response_model=UserOut, status_code=201)
async def api_create_user(
    data: UserCreate,
    session: AsyncSession = Depends(get_session),
    _admin: User = Depends(require_roles("admin")),
):
    try:
        user = await create_user(session, data)
        await record_audit(_admin, "create", "utilizador", user.id, user.username)
        return user
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.put("/{user_id}", response_model=UserOut)
async def api_update_user(
    user_id: int,
    data: UserUpdate,
    session: AsyncSession = Depends(get_session),
    _admin: User = Depends(require_roles("admin")),
):
    user = await get_user(session, user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="Utilizador não encontrado")
    try:
        user = await update_user(session, user, data)
        await record_audit(_admin, "update", "utilizador", user.id, user.username)
        return user
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.delete("/{user_id}", status_code=204)
async def api_delete_user(
    user_id: int,
    session: AsyncSession = Depends(get_session),
    admin: User = Depends(require_roles("admin")),
):
    user = await get_user(session, user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="Utilizador não encontrado")
    if user.id == admin.id:
        raise HTTPException(status_code=400, detail="Não pode remover o seu próprio utilizador")
    try:
        await delete_user(session, user)
        await record_audit(admin, "delete", "utilizador", user_id, user.username)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
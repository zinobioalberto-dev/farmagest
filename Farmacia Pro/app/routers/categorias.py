from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import get_current_user
from app.database import get_session
from app.models import Categoria, User
from app.schemas import CategoriaCreate, CategoriaOut
from app.services import create_categoria, delete_categoria, list_categorias

router = APIRouter(prefix="/api/categorias", tags=["categorias"])


@router.get("", response_model=list[CategoriaOut])
async def api_list_categorias(
    session: AsyncSession = Depends(get_session),
    _user: User = Depends(get_current_user),
):
    return await list_categorias(session)


@router.post("", response_model=CategoriaOut, status_code=201)
async def api_create_categoria(
    data: CategoriaCreate,
    session: AsyncSession = Depends(get_session),
    _user: User = Depends(get_current_user),
):
    try:
        return await create_categoria(session, data)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.delete("/{categoria_id}", status_code=204)
async def api_delete_categoria(
    categoria_id: int,
    session: AsyncSession = Depends(get_session),
    _user: User = Depends(get_current_user),
):
    categoria = await session.get(Categoria, categoria_id)
    if categoria is None:
        raise HTTPException(status_code=404, detail="Categoria não encontrada")
    try:
        await delete_categoria(session, categoria)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
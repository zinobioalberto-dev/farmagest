from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import require_roles
from app.database import get_session
from app.models import User
from app.schemas import (
    ConciliacaoOut,
    InventarioCreate,
    InventarioItemInput,
    InventarioItemOut,
    InventarioOut,
    InventarioStatus,
    InventarioUpdate,
)
from app.services import (
    add_inventario_item,
    aplicar_conciliacao,
    conciliar_inventario,
    concluir_inventario,
    create_inventario,
    get_inventario,
    list_inventarios,
    update_inventario,
)

router = APIRouter(prefix="/api/inventarios", tags=["inventarios"])


@router.post("", response_model=InventarioOut)
async def api_create_inventario(
    data: InventarioCreate,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(require_roles("admin", "director_tecnico")),
):
    return await create_inventario(session, data, current_user.id)


@router.get("", response_model=list[InventarioOut])
async def api_list_inventarios(
    status: InventarioStatus | None = None,
    session: AsyncSession = Depends(get_session),
    _admin: User = Depends(require_roles("admin", "director_tecnico")),
):
    return await list_inventarios(session, status)


@router.get("/{inventario_id}", response_model=InventarioOut)
async def api_get_inventario(
    inventario_id: int,
    session: AsyncSession = Depends(get_session),
    _admin: User = Depends(require_roles("admin", "director_tecnico")),
):
    inv = await get_inventario(session, inventario_id)
    if not inv:
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail="Inventário não encontrado")
    return inv


@router.patch("/{inventario_id}", response_model=InventarioOut)
async def api_update_inventario(
    inventario_id: int,
    data: InventarioUpdate,
    session: AsyncSession = Depends(get_session),
    _admin: User = Depends(require_roles("admin", "director_tecnico")),
):
    inv = await update_inventario(session, inventario_id, data)
    if not inv:
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail="Inventário não encontrado")
    return inv


@router.post("/{inventario_id}/itens", response_model=InventarioItemOut)
async def api_add_inventario_item(
    inventario_id: int,
    data: InventarioItemInput,
    session: AsyncSession = Depends(get_session),
    _admin: User = Depends(require_roles("admin", "director_tecnico")),
):
    inv = await get_inventario(session, inventario_id)
    if not inv:
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail="Inventário não encontrado")
    if inv.status != InventarioStatus.EM_ANDAMENTO:
        from fastapi import HTTPException
        raise HTTPException(status_code=400, detail="Inventário não está em andamento")
    return await add_inventario_item(session, inventario_id, data)


@router.post("/{inventario_id}/concluir", response_model=InventarioOut)
async def api_concluir_inventario(
    inventario_id: int,
    session: AsyncSession = Depends(get_session),
    _admin: User = Depends(require_roles("admin", "director_tecnico")),
):
    inv = await concluir_inventario(session, inventario_id)
    if not inv:
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail="Inventário não encontrado")
    return inv


@router.get("/{inventario_id}/conciliacao", response_model=ConciliacaoOut)
async def api_conciliar_inventario(
    inventario_id: int,
    session: AsyncSession = Depends(get_session),
    _admin: User = Depends(require_roles("admin", "director_tecnico")),
):
    conciliacao = await conciliar_inventario(session, inventario_id)
    if not conciliacao:
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail="Inventário não encontrado")
    return conciliacao


@router.post("/{inventario_id}/aplicar")
async def api_aplicar_conciliacao(
    inventario_id: int,
    session: AsyncSession = Depends(get_session),
    _admin: User = Depends(require_roles("admin")),
):
    ok = await aplicar_conciliacao(session, inventario_id)
    if not ok:
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail="Inventário não encontrado ou não concluído")
    return {"ok": True, "message": "Conciliação aplicada com sucesso"}
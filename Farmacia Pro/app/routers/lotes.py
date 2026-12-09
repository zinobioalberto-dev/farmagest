from fastapi import APIRouter, Depends, Form
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import require_roles
from app.database import get_session
from app.models import User
from app.schemas import LoteCreate, LoteOut, LoteUpdate
from app.services import (
    alertas_validade,
    consumir_stock_fefo,
    create_lote,
    delete_lote,
    get_lote,
    get_stock_por_lote,
    list_lotes,
    update_lote,
)

router = APIRouter(prefix="/api/lotes", tags=["lotes"])


@router.post("", response_model=LoteOut)
async def api_create_lote(
    data: LoteCreate,
    session: AsyncSession = Depends(get_session),
    _admin: User = Depends(require_roles("admin", "director_tecnico")),
):
    return await create_lote(session, data)


@router.get("", response_model=list[LoteOut])
async def api_list_lotes(
    produto_id: int | None = None,
    apenas_com_stock: bool = False,
    validade_proxima_dias: int | None = None,
    session: AsyncSession = Depends(get_session),
    _admin: User = Depends(require_roles("admin", "director_tecnico")),
):
    return await list_lotes(session, produto_id, apenas_com_stock, validade_proxima_dias)


@router.get("/{lote_id}", response_model=LoteOut)
async def api_get_lote(
    lote_id: int,
    session: AsyncSession = Depends(get_session),
    _admin: User = Depends(require_roles("admin", "director_tecnico")),
):
    lote = await get_lote(session, lote_id)
    if not lote:
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail="Lote não encontrado")
    return lote


@router.patch("/{lote_id}", response_model=LoteOut)
async def api_update_lote(
    lote_id: int,
    data: LoteUpdate,
    session: AsyncSession = Depends(get_session),
    _admin: User = Depends(require_roles("admin", "director_tecnico")),
):
    lote = await update_lote(session, lote_id, data)
    if not lote:
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail="Lote não encontrado")
    return lote


@router.delete("/{lote_id}")
async def api_delete_lote(
    lote_id: int,
    session: AsyncSession = Depends(get_session),
    _admin: User = Depends(require_roles("admin")),
):
    ok = await delete_lote(session, lote_id)
    if not ok:
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail="Lote não encontrado")
    return {"ok": True}


@router.get("/produto/{produto_id}/stock", response_model=list[LoteOut])
async def api_stock_por_lote(
    produto_id: int,
    session: AsyncSession = Depends(get_session),
    _admin: User = Depends(require_roles("admin", "director_tecnico")),
):
    """Retorna stock FEFO real por lote para um produto"""
    return await get_stock_por_lote(session, produto_id)


@router.post("/consumir-fefo")
async def api_consumir_fefo(
    produto_id: int = Form(...),
    quantidade: int = Form(...),
    encomenda_id: int | None = Form(None),
    lote_override: int | None = Form(None),
    observacao: str | None = Form(None),
    session: AsyncSession = Depends(get_session),
    _admin: User = Depends(require_roles("admin", "director_tecnico")),
):
    """Consome stock seguindo FEFO (First Expired, First Out)"""
    try:
        consumidos = await consumir_stock_fefo(
            session, produto_id, quantidade, encomenda_id, lote_override, observacao
        )
        return {"consumidos": [{"lote_id": lt.id, "codigo": lt.codigo, "quantidade": q} for lt, q in consumidos]}
    except ValueError as e:
        from fastapi import HTTPException
        raise HTTPException(status_code=400, detail=str(e)) from None


@router.post("/alertas-validade")
async def api_alertas_validade(
    dias: int = 30,
    session: AsyncSession = Depends(get_session),
    _admin: User = Depends(require_roles("admin", "director_tecnico")),
):
    """Gera alertas de validade próxima baseados em lotes reais"""
    criados = await alertas_validade(session, dias)
    return {"alertas_criados": criados}
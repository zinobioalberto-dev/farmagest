from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import get_current_user
from app.database import get_session
from app.models import User
from app.schemas import ProdutoCreate, ProdutoOut, ProdutoUpdate, StockUpdate
from app.services import (
    count_produtos,
    create_produto,
    delete_produto,
    get_produto,
    get_produto_by_codigo,
    list_produtos,
    record_audit,
    set_produto_codigo,
    set_stock,
    update_produto,
)

router = APIRouter(prefix="/api/produtos", tags=["produtos"])


@router.get("", response_model=list[ProdutoOut])
async def api_list_produtos(
    q: str | None = None,
    categoria_id: int | None = None,
    limit: int | None = None,
    offset: int = 0,
    session: AsyncSession = Depends(get_session),
    _user: User = Depends(get_current_user),
):
    return await list_produtos(
        session, q=q, categoria_id=categoria_id, limit=limit, offset=offset
    )


@router.get("/count")
async def api_count_produtos(
    q: str | None = None,
    categoria_id: int | None = None,
    session: AsyncSession = Depends(get_session),
    _user: User = Depends(get_current_user),
):
    return {"total": await count_produtos(session, q=q, categoria_id=categoria_id)}


@router.get("/by-codigo/{codigo}", response_model=ProdutoOut)
async def api_get_by_codigo(
    codigo: str,
    session: AsyncSession = Depends(get_session),
    _user: User = Depends(get_current_user),
):
    produto = await get_produto_by_codigo(session, codigo)
    if produto is None:
        raise HTTPException(status_code=404, detail="Produto não encontrado para o código")
    return produto


@router.put("/{produto_id}/codigo", response_model=ProdutoOut)
async def api_set_codigo(
    produto_id: int,
    codigo: str,
    session: AsyncSession = Depends(get_session),
    _user: User = Depends(get_current_user),
):
    produto = await get_produto(session, produto_id)
    if produto is None:
        raise HTTPException(status_code=404, detail="Produto não encontrado")
    try:
        await set_produto_codigo(session, produto_id, codigo)
        produto.codigo = codigo
        await record_audit(_user, "codigo", "produto", produto_id, codigo)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return produto


@router.get("/{produto_id}", response_model=ProdutoOut)
async def api_get_produto(
    produto_id: int,
    session: AsyncSession = Depends(get_session),
    _user: User = Depends(get_current_user),
):
    produto = await get_produto(session, produto_id)
    if produto is None:
        raise HTTPException(status_code=404, detail="Produto não encontrado")
    return produto


@router.post("", response_model=ProdutoOut, status_code=201)
async def api_create_produto(
    data: ProdutoCreate,
    session: AsyncSession = Depends(get_session),
    _user: User = Depends(get_current_user),
):
    try:
        produto = await create_produto(session, data)
        await record_audit(_user, "create", "produto", produto.id, data.nome)
        return produto
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.put("/{produto_id}", response_model=ProdutoOut)
async def api_update_produto(
    produto_id: int,
    data: ProdutoUpdate,
    session: AsyncSession = Depends(get_session),
    _user: User = Depends(get_current_user),
):
    produto = await get_produto(session, produto_id)
    if produto is None:
        raise HTTPException(status_code=404, detail="Produto não encontrado")
    try:
        produto = await update_produto(session, produto, data)
        await record_audit(_user, "update", "produto", produto.id, data.model_dump(exclude_unset=True))
        return produto
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.patch("/{produto_id}/stock", response_model=ProdutoOut)
async def api_set_stock(
    produto_id: int,
    data: StockUpdate,
    session: AsyncSession = Depends(get_session),
    _user: User = Depends(get_current_user),
):
    produto = await get_produto(session, produto_id)
    if produto is None:
        raise HTTPException(status_code=404, detail="Produto não encontrado")
    try:
        produto = await set_stock(session, produto, data.estoque)
        await record_audit(_user, "stock", "produto", produto.id, f"estoque={data.estoque}")
        return produto
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.delete("/{produto_id}", status_code=204)
async def api_delete_produto(
    produto_id: int,
    session: AsyncSession = Depends(get_session),
    _user: User = Depends(get_current_user),
):
    produto = await get_produto(session, produto_id)
    if produto is None:
        raise HTTPException(status_code=404, detail="Produto não encontrado")
    try:
        await delete_produto(session, produto)
        await record_audit(_user, "delete", "produto", produto_id, produto.nome)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
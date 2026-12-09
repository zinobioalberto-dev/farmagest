from fastapi import APIRouter, Depends, File, HTTPException, Response, UploadFile
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import get_current_user
from app.database import get_session
from app.models import User
from app.schemas import (
    AlertaOut,
    EncomendaCreate,
    EncomendaOut,
    EncomendaUpdate,
    RastreabilidadeOut,
)
from app.services import (
    build_quote_pdf,
    build_receipt_pdf,
    count_encomendas,
    create_encomenda,
    gerar_alertas,
    get_encomenda,
    list_alertas,
    list_encomendas,
    list_produtos,
    list_rastreabilidade,
    marcar_alerta_lido,
    notify_low_stock,
    record_audit,
    update_encomenda,
)

router = APIRouter(prefix="/api/encomendas", tags=["encomendas"])


@router.get("", response_model=list[EncomendaOut])
async def api_list_encomendas(
    q: str | None = None,
    limit: int | None = None,
    offset: int = 0,
    session: AsyncSession = Depends(get_session),
    _user: User = Depends(get_current_user),
):
    return await list_encomendas(session, q=q, limit=limit, offset=offset)


@router.get("/count")
async def api_count_encomendas(
    q: str | None = None,
    session: AsyncSession = Depends(get_session),
    _user: User = Depends(get_current_user),
):
    return {"total": await count_encomendas(session, q=q)}


# Alertas
@router.post("/alertas/gerar")
async def api_gerar_alertas(
    session: AsyncSession = Depends(get_session),
    _user: User = Depends(get_current_user),
):
    count = await gerar_alertas(session)
    return {"alertas_criados": count}


@router.get("/alertas", response_model=list[AlertaOut])
async def api_list_alertas(
    apenas_nao_lidos: bool = False,
    limit: int = 100,
    session: AsyncSession = Depends(get_session),
    _user: User = Depends(get_current_user),
):
    await gerar_alertas(session)
    return await list_alertas(session, apenas_nao_lidos, limit)


@router.patch("/alertas/{alerta_id}/ler")
async def api_marcar_alerta_lido(
    alerta_id: int,
    session: AsyncSession = Depends(get_session),
    _user: User = Depends(get_current_user),
):
    alerta = await marcar_alerta_lido(session, alerta_id)
    if alerta is None:
        raise HTTPException(status_code=404, detail="Alerta não encontrado")
    return alerta


# Rastreabilidade
@router.get("/rastreabilidade", response_model=list[RastreabilidadeOut])
async def api_list_rastreabilidade(
    produto_id: int | None = None,
    encomenda_id: int | None = None,
    tipo: str | None = None,
    limit: int = 100,
    session: AsyncSession = Depends(get_session),
    _user: User = Depends(get_current_user),
):
    return await list_rastreabilidade(session, produto_id, encomenda_id, tipo, limit)


@router.get("/{encomenda_id}", response_model=EncomendaOut)
async def api_get_encomenda(
    encomenda_id: int,
    session: AsyncSession = Depends(get_session),
    _user: User = Depends(get_current_user),
):
    encomenda = await get_encomenda(session, encomenda_id)
    if encomenda is None:
        raise HTTPException(status_code=404, detail="Encomenda não encontrada")
    return encomenda


@router.post("", response_model=EncomendaOut, status_code=201)
async def api_create_encomenda(
    data: EncomendaCreate,
    session: AsyncSession = Depends(get_session),
    _user: User = Depends(get_current_user),
):
    try:
        encomenda = await create_encomenda(session, data)
        await record_audit(_user, "create", "encomenda", encomenda.id, data.cliente_nome)
        await notify_low_stock(await list_produtos(session))
        return encomenda
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/{encomenda_id}/receipt")
async def api_receipt(
    encomenda_id: int,
    session: AsyncSession = Depends(get_session),
    _user: User = Depends(get_current_user),
):
    encomenda = await get_encomenda(session, encomenda_id)
    if encomenda is None:
        raise HTTPException(status_code=404, detail="Encomenda não encontrada")
    pdf = build_receipt_pdf(encomenda)
    return Response(
        content=pdf,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="recibo_{encomenda_id}.pdf"'},
    )


@router.get("/{encomenda_id}/quote")
async def api_quote(
    encomenda_id: int,
    session: AsyncSession = Depends(get_session),
    _user: User = Depends(get_current_user),
):
    encomenda = await get_encomenda(session, encomenda_id)
    if encomenda is None:
        raise HTTPException(status_code=404, detail="Encomenda não encontrada")
    pdf = build_quote_pdf(encomenda)
    return Response(
        content=pdf,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="cotacao_{encomenda_id}.pdf"'},
    )


@router.patch("/{encomenda_id}", response_model=EncomendaOut)
async def api_update_encomenda(
    encomenda_id: int,
    data: EncomendaUpdate,
    session: AsyncSession = Depends(get_session),
    _user: User = Depends(get_current_user),
):
    encomenda = await update_encomenda(session, encomenda_id, data)
    if encomenda is None:
        raise HTTPException(status_code=404, detail="Encomenda não encontrada")
    await record_audit(_user, "update", "encomenda", encomenda_id, f"status={data.status}")
    return encomenda


@router.post("/{encomenda_id}/foto")
async def api_upload_foto(
    encomenda_id: int,
    file: UploadFile = File(...),
    session: AsyncSession = Depends(get_session),
    _user: User = Depends(get_current_user),
):
    encomenda = await get_encomenda(session, encomenda_id)
    if encomenda is None:
        raise HTTPException(status_code=404, detail="Encomenda não encontrada")
    
    # Salvar ficheiro (em produção usar storage adequado)
    import os
    upload_dir = "uploads/encomendas"
    os.makedirs(upload_dir, exist_ok=True)
    filename = f"{encomenda_id}_{file.filename}"
    filepath = os.path.join(upload_dir, filename)
    
    content = await file.read()
    with open(filepath, "wb") as f:
        f.write(content)
    
    encomenda.foto_url = f"/{filepath}"
    await session.commit()
    await record_audit(_user, "upload_foto", "encomenda", encomenda_id, filename)
    return {"foto_url": encomenda.foto_url}
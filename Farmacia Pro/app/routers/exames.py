from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.database import get_session
from app.models import Exame, Venda
from app.schemas import ExameCreate, ExameOut

router = APIRouter(prefix="/api/exames", tags=["exames"])


@router.get("", response_model=list[ExameOut])
async def list_exames(session: AsyncSession = Depends(get_session)):
    result = await session.execute(select(Exame).order_by(Exame.id.desc()))
    return result.scalars().all()


@router.post("", response_model=ExameOut)
async def create_exame(data: ExameCreate, session: AsyncSession = Depends(get_session)):
    valor = 0.0
    if data.tensao_arterial:
        valor += 15.0
    if data.glicose is not None:
        valor += 200.0
    if data.tdr_malaria:
        valor += 150.0
    exame = Exame(**data.model_dump(), valor=valor)
    session.add(exame)
    await session.flush()
    if valor > 0:
        venda = Venda(
            cliente_nome=data.paciente or "Consumidor Final",
            forma_pagamento="Numerário",
            origem="BALCAO",
            total=valor,
            exame_id=exame.id,
        )
        session.add(venda)
        await session.flush()
        exame.venda_id = venda.id
    await session.commit()
    await session.refresh(exame)
    return exame

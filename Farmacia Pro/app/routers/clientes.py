from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.database import get_session
from app.models import Cliente
from app.schemas import ClienteCreate, ClienteOut

router = APIRouter(prefix="/api/clientes", tags=["clientes"])


@router.get("", response_model=list[ClienteOut])
async def list_clientes(session: AsyncSession = Depends(get_session)):
    result = await session.execute(select(Cliente).order_by(Cliente.id.desc()))
    return result.scalars().all()


@router.post("", response_model=ClienteOut)
async def create_cliente(data: ClienteCreate, session: AsyncSession = Depends(get_session)):
    c = Cliente(**data.model_dump())
    session.add(c)
    await session.commit()
    await session.refresh(c)
    return c

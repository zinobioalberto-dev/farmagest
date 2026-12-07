from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.database import get_session
from app.models import Fornecedor
from app.schemas import FornecedorCreate, FornecedorOut

router = APIRouter(prefix="/api/fornecedores", tags=["fornecedores"])


@router.get("", response_model=list[FornecedorOut])
async def list_fornecedores(session: AsyncSession = Depends(get_session)):
    result = await session.execute(select(Fornecedor).order_by(Fornecedor.id.desc()))
    return result.scalars().all()


@router.post("", response_model=FornecedorOut)
async def create_fornecedor(data: FornecedorCreate, session: AsyncSession = Depends(get_session)):
    f = Fornecedor(**data.model_dump())
    session.add(f)
    await session.commit()
    await session.refresh(f)
    return f

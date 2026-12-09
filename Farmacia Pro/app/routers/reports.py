from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import require_roles
from app.database import get_session
from app.models import User
from app.schemas import ReportOut
from app.services import (
    build_report,
    get_dashboard_stats,
    get_encomendas_status,
    get_stock_categoria,
    get_top_produtos,
    get_vendas_30d,
)

router = APIRouter(prefix="/api", tags=["reports"])


@router.get("/reports", response_model=ReportOut)
async def api_reports(
    session: AsyncSession = Depends(get_session),
    _admin: User = Depends(require_roles("admin")),
):
    return await build_report(session)


@router.get("/reports/dashboard/stats")
async def api_dashboard_stats(
    session: AsyncSession = Depends(get_session),
    _admin: User = Depends(require_roles("admin", "director_tecnico")),
):
    return await get_dashboard_stats(session)


@router.get("/reports/vendas-30d")
async def api_vendas_30d(
    session: AsyncSession = Depends(get_session),
    _admin: User = Depends(require_roles("admin", "director_tecnico")),
):
    return await get_vendas_30d(session)


@router.get("/reports/top-produtos")
async def api_top_produtos(
    session: AsyncSession = Depends(get_session),
    _admin: User = Depends(require_roles("admin", "director_tecnico")),
):
    return await get_top_produtos(session)


@router.get("/reports/encomendas-status")
async def api_encomendas_status(
    session: AsyncSession = Depends(get_session),
    _admin: User = Depends(require_roles("admin", "director_tecnico")),
):
    return await get_encomendas_status(session)


@router.get("/reports/stock-categoria")
async def api_stock_categoria(
    session: AsyncSession = Depends(get_session),
    _admin: User = Depends(require_roles("admin", "director_tecnico")),
):
    return await get_stock_categoria(session)
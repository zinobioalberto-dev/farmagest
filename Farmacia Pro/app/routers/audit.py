from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import exigir_perfis as require_roles
from app.database import get_session
from app.models import Utilizador as User
from app.schemas import AuditOut
from app.services import list_audit

router = APIRouter(prefix="/api", tags=["audit"])


@router.get("/audit", response_model=list[AuditOut])
async def api_audit(
    limit: int = 100,
    session: AsyncSession = Depends(get_session),
    _admin: User = Depends(require_roles("admin")),
):
    return await list_audit(session, limit)
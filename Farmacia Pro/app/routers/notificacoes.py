from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import get_current_user, require_roles
from app.database import get_session
from app.models import User
from app.schemas import NotifPreferences, NotifTestRequest, PushSubscription
from app.services import (
    send_alerta_notifications,
    send_test_notification,
    update_push_subscription,
    update_user_notif_prefs,
)

router = APIRouter(prefix="/api/notificacoes", tags=["notificacoes"])


@router.get("/preferencias", response_model=NotifPreferences)
async def get_notif_preferences(
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    """Retorna as preferências de notificação do utilizador atual"""
    return NotifPreferences(
        email_ruptura=current_user.notif_email_ruptura,
        email_stock_baixo=current_user.notif_email_stock_baixo,
        email_validade=current_user.notif_email_validade,
        email_pedido=current_user.notif_email_pedido,
        push_ruptura=current_user.notif_push_ruptura,
        push_stock_baixo=current_user.notif_push_stock_baixo,
        push_validade=current_user.notif_push_validade,
        push_pedido=current_user.notif_push_pedido,
    )


@router.patch("/preferencias", response_model=NotifPreferences)
async def update_notif_preferences(
    prefs: NotifPreferences,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    """Atualiza as preferências de notificação do utilizador atual"""
    user = await update_user_notif_prefs(session, current_user.id, prefs.model_dump())
    return NotifPreferences(
        email_ruptura=user.notif_email_ruptura,
        email_stock_baixo=user.notif_email_stock_baixo,
        email_validade=user.notif_email_validade,
        email_pedido=user.notif_email_pedido,
        push_ruptura=user.notif_push_ruptura,
        push_stock_baixo=user.notif_push_stock_baixo,
        push_validade=user.notif_push_validade,
        push_pedido=user.notif_push_pedido,
    )


@router.post("/push-subscription")
async def save_push_subscription(
    subscription: PushSubscription,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    """Salva a push subscription do utilizador (para Web Push)"""
    await update_push_subscription(session, current_user.id, subscription.model_dump())
    return {"ok": True}


@router.get("/vapid-public-key")
async def get_vapid_public_key():
    """Retorna a chave pública VAPID para subscrição push"""
    from app.config import settings
    public_key = getattr(settings, 'VAPID_PUBLIC_KEY', None)
    if not public_key:
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail="Push notifications não configuradas")
    return {"public_key": public_key}


@router.post("/test")
async def send_test_notification_endpoint(
    data: NotifTestRequest,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    """Envia notificação de teste para o utilizador atual"""
    ok = await send_test_notification(session, current_user.id, data.tipo, data.canal)
    if ok:
        return {"ok": True, "message": "Notificação de teste enviada"}
    from fastapi import HTTPException
    raise HTTPException(status_code=400, detail="Falha ao enviar notificação de teste")


@router.post("/enviar-alerta/{alerta_tipo}")
async def enviar_alerta_manual(
    alerta_tipo: str,
    mensagem: str,
    produto_nome: str = "",
    session: AsyncSession = Depends(get_session),
    _admin: User = Depends(require_roles("admin")),
):
    """Envia notificação manual de alerta (apenas admin)"""
    await send_alerta_notifications(session, alerta_tipo, mensagem, produto_nome)
    return {"ok": True, "message": "Notificações enviadas"}
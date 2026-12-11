from email.message import EmailMessage
import smtplib

from app.auth import MINUTOS_EXPIRACAO_RECUPERACAO
from app.config import settings


def enviar_email_recuperacao(destinatario: str, codigo: str) -> tuple[bool, str]:
    if not settings.SMTP_HOST or not settings.SMTP_USER or not settings.SMTP_PASSWORD:
        print(f"[MODO DEV — SEM SMTP] Código para {destinatario}: {codigo}")
        return False, "SMTP não configurado; código registado no console."

    msg = EmailMessage()
    msg["Subject"] = f"{settings.APP_NAME} — Código de Recuperação de Senha"
    msg["From"] = settings.SMTP_FROM or settings.SMTP_USER
    msg["To"] = destinatario
    msg.set_content(
        f"Olá,\n\n"
        f"Recebemos um pedido para redefinir a senha da sua conta no {settings.APP_NAME}.\n"
        f"O seu código de recuperação é: {codigo}\n\n"
        f"Este código expira em {MINUTOS_EXPIRACAO_RECUPERACAO} minutos.\n"
        f"Se não solicitou esta alteração, ignore esta mensagem."
    )

    try:
        with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=15) as servidor:
            if settings.SMTP_USE_TLS:
                servidor.starttls()
            servidor.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
            servidor.send_message(msg)
        return True, "Código enviado por e-mail com sucesso."
    except Exception as exc:
        print(f"[ERRO SMTP] Falha ao enviar para {destinatario}: {exc}")
        print(f"[FALLBACK DEV] Código para {destinatario}: {codigo}")
        return False, f"Falha no envio SMTP ({exc}); código registado no console."

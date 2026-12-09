import json
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

from app.config import settings


class EmailService:
    def __init__(self):
        self.smtp_host = getattr(settings, 'SMTP_HOST', None)
        self.smtp_port = getattr(settings, 'SMTP_PORT', 587)
        self.smtp_user = getattr(settings, 'SMTP_USER', None)
        self.smtp_password = getattr(settings, 'SMTP_PASSWORD', None)
        self.from_email = getattr(settings, 'FROM_EMAIL', None)
        self.enabled = all([self.smtp_host, self.smtp_user, self.smtp_password, self.from_email])

    async def send_email(self, to_email: str, subject: str, body_html: str, body_text: str | None = None) -> bool:
        if not self.enabled:
            print(f"[EMAIL] Simulado para {to_email}: {subject}")
            return True
        
        try:
            msg = MIMEMultipart("alternative")
            msg["Subject"] = subject
            msg["From"] = self.from_email
            msg["To"] = to_email
            
            if body_text:
                msg.attach(MIMEText(body_text, "plain"))
            msg.attach(MIMEText(body_html, "html"))
            
            with smtplib.SMTP(self.smtp_host, self.smtp_port) as server:
                server.starttls()
                server.login(self.smtp_user, self.smtp_password)
                server.send_message(msg)
            
            print(f"[EMAIL] Enviado para {to_email}: {subject}")
            return True
        except Exception as e:
            print(f"[EMAIL] Erro ao enviar para {to_email}: {e}")
            return False

    async def send_alerta_email(self, to_email: str, alerta_tipo: str, mensagem: str, produto_nome: str = "") -> bool:
        tipo_labels = {
            "ruptura": "🔴 RUPTURA DE STOCK",
            "stock_baixo": "🟡 STOCK BAIXO",
            "validade_proxima": "🟠 VALIDADE PRÓXIMA",
            "pedido_pendente": "🔵 PEDIDO PENDENTE",
        }
        
        subject = f"[Farmácia Pro] Alerta: {tipo_labels.get(alerta_tipo, alerta_tipo.upper())}"
        
        body_html = f"""
        <html>
        <body style="font-family: Arial, sans-serif; line-height: 1.6; color: #333;">
            <div style="max-width: 600px; margin: 0 auto; padding: 20px;">
                <div style="background: #0d9488; color: white; padding: 20px; border-radius: 8px 8px 0 0;">
                    <h1 style="margin: 0;">Farmácia Pro</h1>
                    <p style="margin: 10px 0 0;">Sistema de Gestão de Farmácia</p>
                </div>
                <div style="background: #f8fafc; padding: 20px; border: 1px solid #e2e8f0; border-top: none; border-radius: 0 0 8px 8px;">
                    <h2 style="color: #0d9488; margin-top: 0;">{tipo_labels.get(alerta_tipo, 'Alerta')}</h2>
                    <p><strong>Produto:</strong> {produto_nome or 'N/A'}</p>
                    <p><strong>Mensagem:</strong> {mensagem}</p>
                    <p style="margin-top: 20px; padding-top: 20px; border-top: 1px solid #e2e8f0; color: #64748b; font-size: 0.9em;">
                        Este é um alerta automático do sistema Farmácia Pro.<br>
                        Acesse o sistema para ver detalhes e marcar como lido.
                    </p>
                </div>
            </div>
        </body>
        </html>
        """
        
        body_text = f"""
Farmácia Pro - Alerta: {tipo_labels.get(alerta_tipo, alerta_tipo.upper())}

Produto: {produto_nome or 'N/A'}
Mensagem: {mensagem}

Este é um alerta automático do sistema Farmácia Pro.
Acesse o sistema para ver detalhes e marcar como lido.
        """
        
        return await self.send_email(to_email, subject, body_html, body_text)


class PushService:
    """Serviço para notificações push (Web Push / Firebase)"""
    
    def __init__(self):
        self.vapid_private_key = getattr(settings, 'VAPID_PRIVATE_KEY', None)
        self.vapid_public_key = getattr(settings, 'VAPID_PUBLIC_KEY', None)
        self.vapid_claims = {"sub": "mailto:admin@farmaciapro.com"}
        self.enabled = bool(self.vapid_private_key and self.vapid_public_key)
    
    async def send_push(self, subscription: dict, title: str, body: str, data: dict = None) -> bool:
        if not self.enabled:
            print(f"[PUSH] Simulado: {title} - {body}")
            return True
        
        try:
            from pywebpush import webpush
            
            payload = {
                "title": title,
                "body": body,
                "icon": "/icons/icon-192.png",
                "badge": "/icons/icon-72.png",
                "data": data or {},
                "actions": [
                    {"action": "view", "title": "Ver no Sistema"},
                    {"action": "dismiss", "title": "Ignorar"}
                ]
            }
            
            webpush(
                subscription_info=subscription,
                data=json.dumps(payload),
                vapid_private_key=self.vapid_private_key,
                vapid_claims=self.vapid_claims
            )
            
            print(f"[PUSH] Enviado: {title}")
            return True
        except Exception as e:
            print(f"[PUSH] Erro: {e}")
            return False


email_service = EmailService()
push_service = PushService()
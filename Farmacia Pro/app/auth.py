from datetime import datetime, timedelta
import hashlib
import os
import secrets
from fastapi import Depends, Header, HTTPException
from sqlalchemy.orm import Session
from app.database import get_db
from app.models import Utilizador

SESSOES_ATIVAS: dict[str, dict] = {}
TEMPO_SESSAO_HORAS = 12

CODIGOS_RECUPERACAO: dict[str, dict] = {}
MINUTOS_EXPIRACAO_RECUPERACAO = 15


def gerar_codigo_recuperacao(email: str) -> str:
    email_norm = email.strip().lower()
    codigo = f"{secrets.randbelow(1_000_000):06d}"
    CODIGOS_RECUPERACAO[email_norm] = {
        "codigo": codigo,
        "expira_em": datetime.utcnow() + timedelta(minutes=MINUTOS_EXPIRACAO_RECUPERACAO),
    }
    return codigo


def validar_e_consumir_codigo_recuperacao(email: str, codigo: str) -> bool:
    email_norm = email.strip().lower()
    registo = CODIGOS_RECUPERACAO.get(email_norm)
    if not registo:
        return False

    if datetime.utcnow() > registo["expira_em"]:
        CODIGOS_RECUPERACAO.pop(email_norm, None)
        return False

    if not secrets.compare_digest(registo["codigo"], codigo.strip()):
        return False

    CODIGOS_RECUPERACAO.pop(email_norm, None)
    return True


def hash_senha(senha: str) -> str:
    salt = os.urandom(16).hex()
    dk = hashlib.pbkdf2_hmac("sha256", senha.encode(), salt.encode(), 100_000).hex()
    return f"{salt}${dk}"


def verificar_senha(senha: str, senha_hash: str) -> bool:
    try:
        salt, dk = senha_hash.split("$", 1)
    except ValueError:
        return False
    novo_dk = hashlib.pbkdf2_hmac("sha256", senha.encode(), salt.encode(), 100_000).hex()
    return secrets.compare_digest(dk, novo_dk)


def criar_sessao(utilizador_id: int) -> str:
    token = secrets.token_hex(24)
    SESSOES_ATIVAS[token] = {
        "user_id": utilizador_id,
        "expira_em": datetime.utcnow() + timedelta(hours=TEMPO_SESSAO_HORAS),
    }
    return token


def obter_utilizador_atual(
    authorization: str | None = Header(default=None),
    db: Session = Depends(get_db),
) -> Utilizador:
    if not authorization:
        raise HTTPException(status_code=401, detail="Cabeçalho Authorization em falta.")

    partes = authorization.strip().split(" ", 1)
    if len(partes) != 2 or partes[0].lower() != "bearer" or not partes[1].strip():
        raise HTTPException(status_code=401, detail="Formato inválido. Use: Bearer <token>.")

    token = partes[1].strip()
    sessao = SESSOES_ATIVAS.get(token)
    if not sessao:
        raise HTTPException(status_code=401, detail="Token inválido ou sessão inexistente.")

    if datetime.utcnow() > sessao["expira_em"]:
        SESSOES_ATIVAS.pop(token, None)
        raise HTTPException(status_code=401, detail="Sessão expirada. Faça login novamente.")

    user = (
        db.query(Utilizador)
        .filter(Utilizador.id == sessao["user_id"], Utilizador.ativo == True)
        .first()
    )
    if not user:
        SESSOES_ATIVAS.pop(token, None)
        raise HTTPException(status_code=401, detail="Utilizador inativo ou não encontrado.")

    return user


def exigir_perfis(*perfis_permitidos: str):
    def _verifica(user: Utilizador = Depends(obter_utilizador_atual)) -> Utilizador:
        if user.perfil not in perfis_permitidos:
            raise HTTPException(status_code=403, detail="Permissão negada para este perfil.")
        return user

    return _verifica


from app.email import enviar_email_recuperacao

def revogar_sessao(authorization: str | None) -> bool:
    if not authorization:
        return False
    partes = authorization.strip().split(" ", 1)
    if len(partes) != 2 or partes[0].lower() != "bearer":
        return False
    token = partes[1].strip()
    return SESSOES_ATIVAS.pop(token, None) is not None

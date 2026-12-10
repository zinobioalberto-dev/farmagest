from datetime import datetime
from enum import Enum
from typing import Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


class RoleEnum(str, Enum):
    ADMIN = "admin"
    DENTISTA = "dentista"
    RECEPCAO = "recepcao"
    ESTOQUE = "estoque"


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=1, description="Senha informada no login")


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: Optional[str] = None
    token_type: str = "bearer"
    expires_in: int = Field(..., gt=0, description="Tempo de expiração do access_token em segundos")
    user: Optional["UserOut"] = None


class UserBase(BaseModel):
    nome: str = Field(..., min_length=2, max_length=120, description="Nome completo do colaborador")
    email: EmailStr
    telefone: Optional[str] = Field(default=None, max_length=30)
    role: RoleEnum = Field(default=RoleEnum.RECEPCAO, description="Perfil de acesso na clínica")
    cro_ou_registro: Optional[str] = Field(
        default=None,
        max_length=50,
        description="Registro profissional (ex.: CRO / Ordem) quando aplicável",
    )
    ativo: bool = True

    @field_validator("nome")
    @classmethod
    def validar_nome(cls, valor: str) -> str:
        limpo = " ".join(valor.split())
        if len(limpo) < 2:
            raise ValueError("O nome deve ter pelo menos 2 caracteres.")
        return limpo


class UserCreate(UserBase):
    password: str = Field(
        ...,
        min_length=8,
        max_length=128,
        description="Senha em texto puro enviada apenas no cadastro",
    )

    @field_validator("password")
    @classmethod
    def validar_forca_senha(cls, senha: str) -> str:
        if not any(c.isalpha() for c in senha) or not any(c.isdigit() for c in senha):
            raise ValueError("A senha deve conter pelo menos uma letra e um número.")
        return senha


class UserUpdate(BaseModel):
    nome: Optional[str] = Field(default=None, min_length=2, max_length=120)
    email: Optional[EmailStr] = None
    telefone: Optional[str] = Field(default=None, max_length=30)
    role: Optional[RoleEnum] = None
    cro_ou_registro: Optional[str] = Field(default=None, max_length=50)
    ativo: Optional[bool] = None
    password: Optional[str] = Field(
        default=None,
        min_length=8,
        max_length=128,
        description="Nova senha (opcional na edição)",
    )

    @field_validator("nome")
    @classmethod
    def validar_nome_opcional(cls, valor: Optional[str]) -> Optional[str]:
        if valor is None:
            return None
        limpo = " ".join(valor.split())
        if len(limpo) < 2:
            raise ValueError("O nome deve ter pelo menos 2 caracteres.")
        return limpo

    @field_validator("password")
    @classmethod
    def validar_senha_opcional(cls, senha: Optional[str]) -> Optional[str]:
        if senha is None:
            return None
        if not any(c.isalpha() for c in senha) or not any(c.isdigit() for c in senha):
            raise ValueError("A nova senha deve conter pelo menos uma letra e um número.")
        return senha


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    nome: str
    email: EmailStr
    telefone: Optional[str] = None
    role: RoleEnum
    cro_ou_registro: Optional[str] = None
    ativo: bool
    criado_em: Optional[datetime] = None
    atualizado_em: Optional[datetime] = None


TokenResponse.model_rebuild()

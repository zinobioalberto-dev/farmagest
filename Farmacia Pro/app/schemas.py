from datetime import date, datetime
from enum import Enum
from typing import List, Optional

from pydantic import BaseModel, Field


class PerfilUtilizador(str, Enum):
    ADMINISTRADOR = "ADMINISTRADOR"
    CAIXA = "CAIXA"
    CLIENTE = "CLIENTE"


class RegisterRequest(BaseModel):
    nome: str = Field(..., min_length=2, max_length=120)
    email: str = Field(..., min_length=5, max_length=150)
    senha: str = Field(..., min_length=6, max_length=128)
    perfil: PerfilUtilizador = PerfilUtilizador.CLIENTE


class LoginRequest(BaseModel):
    email: str = Field(..., min_length=5, max_length=150)
    senha: str = Field(..., min_length=1, max_length=128)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    perfil: PerfilUtilizador
    nome: str


class UserOut(BaseModel):
    id: int
    nome: str
    email: str
    perfil: PerfilUtilizador
    ativo: bool

    class Config:
        from_attributes = True


class CategoriaCreate(BaseModel):
    nome: str = Field(..., min_length=2, max_length=80)
    descricao: Optional[str] = Field(default=None, max_length=255)


class CategoriaOut(BaseModel):
    id: int
    nome: str
    descricao: Optional[str] = None

    class Config:
        from_attributes = True


class ProdutoCreate(BaseModel):
    sku: str = Field(..., min_length=2, max_length=50)
    nome: str = Field(..., min_length=2, max_length=150)
    categoria_id: Optional[int] = None
    categoria: Optional[str] = "Geral"
    preco_venda: float = Field(..., gt=0)
    stock_minimo: int = Field(default=10, ge=0)
    requer_receita: bool = False


class ProdutoOut(BaseModel):
    id: int
    sku: str
    nome: str
    categoria_id: Optional[int] = None
    categoria: str = "Geral"
    preco_venda: float
    stock_minimo: int
    requer_receita: bool
    ativo: bool
    stock_total: int = 0

    class Config:
        from_attributes = True


class LoteCreate(BaseModel):
    produto_id: int
    codigo_lote: str = Field(..., min_length=1, max_length=80)
    data_validade: date
    quantidade: int = Field(..., gt=0)
    custo_unitario: float = Field(default=0.0, ge=0)
    observacao: Optional[str] = "Entrada de lote"


class LoteOut(BaseModel):
    id: int
    produto_id: int
    produto_nome: Optional[str] = None
    codigo_lote: str
    data_validade: date
    quantidade: int
    custo_unitario: float

    class Config:
        from_attributes = True


class ItemVendaInput(BaseModel):
    produto_id: int
    quantidade: int = Field(..., gt=0)


class VendaCreate(BaseModel):
    cliente_nome: str = "Consumidor Final"
    forma_pagamento: str = "Numerário"
    itens: List[ItemVendaInput] = Field(..., min_length=1)


class VendaOut(BaseModel):
    id: int
    cliente_nome: str
    forma_pagamento: str
    origem: str
    total: float
    criado_em: datetime

    class Config:
        from_attributes = True


class InventarioAjusteCreate(BaseModel):
    lote_id: int
    stock_contado: int = Field(..., ge=0)
    motivo: str = Field(..., min_length=3, max_length=255)


class InventarioOut(BaseModel):
    id: int
    lote_id: int
    stock_sistema: int
    stock_contado: int
    diferenca: int
    motivo: str
    criado_em: datetime

    class Config:
        from_attributes = True


class ItemEncomendaInput(BaseModel):
    produto_id: int
    quantidade: int = Field(..., gt=0)


class EncomendaCreate(BaseModel):
    cliente_nome: str = Field(..., min_length=2, max_length=120)
    contacto: str = Field(..., min_length=5, max_length=80)
    endereco_entrega: str = Field(..., min_length=3, max_length=255)
    modalidade: str = "ENTREGA"
    observacoes: Optional[str] = None
    itens: List[ItemEncomendaInput] = Field(..., min_length=1)


class EncomendaStatusUpdate(BaseModel):
    status: str
    forma_pagamento: str = "Pagamento na Entrega"


class ItemEncomendaOut(BaseModel):
    produto_id: int
    produto_nome: Optional[str] = None
    quantidade: int
    preco_unitario: float
    subtotal: float

    class Config:
        from_attributes = True


class EncomendaOut(BaseModel):
    id: int
    cliente_nome: str
    contacto: str
    endereco_entrega: str
    modalidade: str
    observacoes: Optional[str]
    status: str
    total_estimado: float
    venda_id: Optional[int]
    criado_em: datetime
    itens: List[ItemEncomendaOut] = []

    class Config:
        from_attributes = True


class AlertaOut(BaseModel):
    id: int
    tipo: str
    mensagem: str
    lido: bool
    criado_em: datetime

    class Config:
        from_attributes = True


class PasswordChange(BaseModel):
    senha_atual: str
    nova_senha: str = Field(..., min_length=6, max_length=128)


class RefreshRequest(BaseModel):
    refresh_token: str

class RecuperarSenhaRequest(BaseModel):
    email: str = Field(..., min_length=5, max_length=150)


class RedefinirSenhaRequest(BaseModel):
    email: str = Field(..., min_length=5, max_length=150)
    codigo: str = Field(..., min_length=4, max_length=20)
    nova_senha: str = Field(..., min_length=6, max_length=128)

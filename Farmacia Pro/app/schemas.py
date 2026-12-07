import re
from datetime import datetime
from enum import Enum

from pydantic import BaseModel, ConfigDict, Field, field_validator


def _validate_password_strength(value: str) -> str:
    if len(value) < 8:
        raise ValueError("A palavra-passe deve ter pelo menos 8 caracteres")
    if not re.search(r"[A-Za-z]", value) or not re.search(r"\d", value):
        raise ValueError("A palavra-passe deve conter letras e números")
    return value


class CategoriaBase(BaseModel):
    nome: str = Field(..., min_length=1, max_length=100)


class CategoriaCreate(CategoriaBase):
    pass


class CategoriaOut(CategoriaBase):
    id: int

    model_config = ConfigDict(from_attributes=True)


class ProdutoBase(BaseModel):
    nome: str = Field(..., min_length=1, max_length=150)
    descricao: str | None = Field(None, max_length=255)
    localizacao: str | None = Field(None, max_length=100)
    preco: float = Field(..., gt=0)
    estoque: int = Field(0, ge=0)
    categoria_id: int | None = None


class ProdutoCreate(ProdutoBase):
    pass


class ProdutoUpdate(BaseModel):
    nome: str | None = Field(None, min_length=1, max_length=150)
    descricao: str | None = Field(None, max_length=255)
    localizacao: str | None = Field(None, max_length=100)
    preco: float | None = Field(None, gt=0)
    estoque: int | None = Field(None, ge=0)
    categoria_id: int | None = None


class StockUpdate(BaseModel):
    estoque: int = Field(..., ge=0)


class ProdutoOut(ProdutoBase):
    id: int
    codigo: str | None = None
    criado_em: datetime

    model_config = ConfigDict(from_attributes=True)


class ItemEncomendaInput(BaseModel):
    produto_id: int
    quantidade: int = Field(..., gt=0)


class ItemEncomendaOut(BaseModel):
    id: int
    produto_id: int
    quantidade: int
    preco_unitario: float

    model_config = ConfigDict(from_attributes=True)


class UserCreate(BaseModel):
    username: str = Field(..., min_length=3, max_length=80)
    nome: str = Field(..., min_length=1, max_length=150)
    password: str = Field(..., min_length=8)
    role: str = Field(default="director_tecnico", pattern="^(admin|director_tecnico)$")

    _check = field_validator("password")(_validate_password_strength)


class UserUpdate(BaseModel):
    nome: str | None = Field(None, min_length=1, max_length=150)
    email: str | None = Field(None, max_length=150)
    role: str | None = Field(None, pattern="^(admin|director_tecnico)$")
    password: str | None = Field(None, min_length=8)
    notif_email_ruptura: bool | None = None
    notif_email_stock_baixo: bool | None = None
    notif_email_validade: bool | None = None
    notif_email_pedido: bool | None = None
    notif_push_ruptura: bool | None = None
    notif_push_stock_baixo: bool | None = None
    notif_push_validade: bool | None = None
    notif_push_pedido: bool | None = None

    @field_validator("password")
    @classmethod
    def _check(cls, v):
        return _validate_password_strength(v) if v else v


class UserOut(BaseModel):
    id: int
    username: str
    nome: str
    email: str | None = None
    role: str
    notif_email_ruptura: bool = True
    notif_email_stock_baixo: bool = True
    notif_email_validade: bool = True
    notif_email_pedido: bool = True
    notif_push_ruptura: bool = False
    notif_push_stock_baixo: bool = False
    notif_push_validade: bool = False
    notif_push_pedido: bool = False

    model_config = ConfigDict(from_attributes=True)


class LoginRequest(BaseModel):
    username: str
    password: str


class PasswordChange(BaseModel):
    current_password: str
    new_password: str = Field(..., min_length=8)

    _check = field_validator("new_password")(_validate_password_strength)


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    username: str
    nome: str
    role: str


class RefreshRequest(BaseModel):
    refresh_token: str


class AuditOut(BaseModel):
    id: int
    username: str
    action: str
    entity: str
    entity_id: int | None
    details: str | None
    criado_em: datetime

    model_config = ConfigDict(from_attributes=True)


class VendasItem(BaseModel):
    produto: str
    quantidade: int
    total: float


class ReportOut(BaseModel):
    total_encomendas: int
    total_vendas: float
    stock_total: int
    produtos_ruptura: list[str]
    mais_vendidos: list[VendasItem]


class EncomendaCreate(BaseModel):
    cliente_nome: str = Field(..., min_length=1, max_length=150)
    contacto: str | None = Field(None, max_length=50)
    endereco_entrega: str | None = None
    modalidade: str | None = Field(None, pattern="^(ENTREGA|LEVANTAMENTO|BALCAO)$")
    observacoes: str | None = None
    prescricao: str | None = Field(None, max_length=500)
    itens: list[ItemEncomendaInput] = Field(..., min_length=1)


class EncomendaUpdate(BaseModel):
    status: str | None = Field(None, pattern="^(pendente|preparacao|entregue|cancelada)$")
    foto_url: str | None = None
    forma_pagamento: str | None = None


class EncomendaOut(BaseModel):
    id: int
    cliente_nome: str
    contacto: str | None = None
    endereco_entrega: str | None = None
    modalidade: str | None = None
    observacoes: str | None = None
    prescricao: str | None = None
    total: float
    status: str
    foto_url: str | None = None
    criado_em: datetime
    itens: list[ItemEncomendaOut]

    model_config = ConfigDict(from_attributes=True)


class AlertaTipo(str, Enum):
    RUPTURA = "ruptura"
    STOCK_BAIXO = "stock_baixo"
    VALIDADE_PROXIMA = "validade_proxima"
    PEDIDO_PENDENTE = "pedido_pendente"


class AlertaOut(BaseModel):
    id: int
    tipo: AlertaTipo
    produto_id: int | None = None
    encomenda_id: int | None = None
    mensagem: str
    lido: bool
    criado_em: datetime

    model_config = ConfigDict(from_attributes=True)


class MovimentoTipo(str, Enum):
    ENTRADA = "entrada"
    SAIDA_VENDA = "saida_venda"
    SAIDA_ENCOMENDA = "saida_encomenda"
    AJUSTE = "ajuste"
    TRANSFERENCIA = "transferencia"
    PERDA = "perda"
    DEVOLUCAO = "devolucao"


class RastreabilidadeOut(BaseModel):
    id: int
    produto_id: int
    encomenda_id: int | None = None
    tipo: MovimentoTipo
    quantidade: int
    stock_anterior: int
    stock_novo: int
    lote: str | None = None
    validade: str | None = None
    observacao: str | None = None
    criado_em: datetime

    model_config = ConfigDict(from_attributes=True)


class LoteBase(BaseModel):
    produto_id: int
    codigo: str = Field(..., min_length=1, max_length=100)
    quantidade: int = Field(0, ge=0)
    validade: str | None = Field(None, pattern=r"^\d{4}-\d{2}-\d{2}$")
    preco_custo: float | None = Field(None, ge=0)
    fornecedor: str | None = Field(None, max_length=150)


class LoteCreate(LoteBase):
    pass


class LoteUpdate(BaseModel):
    codigo: str | None = Field(None, min_length=1, max_length=100)
    quantidade: int | None = Field(None, ge=0)
    validade: str | None = Field(None, pattern=r"^\d{4}-\d{2}-\d{2}$")
    preco_custo: float | None = Field(None, ge=0)
    fornecedor: str | None = Field(None, max_length=150)


class LoteOut(LoteBase):
    id: int
    criado_em: datetime
    atualizado_em: datetime

    model_config = ConfigDict(from_attributes=True)


class InventarioStatus(str, Enum):
    EM_ANDAMENTO = "em_andamento"
    CONCLUIDO = "concluido"
    CONCILIADO = "conciliado"


class InventarioBase(BaseModel):
    nome: str = Field(..., min_length=1, max_length=150)
    descricao: str | None = None


class InventarioCreate(InventarioBase):
    pass


class InventarioUpdate(BaseModel):
    nome: str | None = Field(None, min_length=1, max_length=150)
    descricao: str | None = None
    status: InventarioStatus | None = None


class InventarioItemInput(BaseModel):
    produto_id: int
    lote_id: int | None = None
    quantidade_contada: int = Field(..., ge=0)
    observacao: str | None = None


class InventarioItemOut(BaseModel):
    id: int
    inventario_id: int
    produto_id: int
    lote_id: int | None = None
    quantidade_contada: int
    quantidade_sistema: int
    diferenca: int
    observacao: str | None = None
    criado_em: datetime

    model_config = ConfigDict(from_attributes=True)


class InventarioOut(InventarioBase):
    id: int
    status: InventarioStatus
    utilizador_id: int
    criado_em: datetime
    concluido_em: datetime | None
    itens: list[InventarioItemOut] = []

    model_config = ConfigDict(from_attributes=True)


class ConciliacaoItem(BaseModel):
    produto_id: int
    produto_nome: str
    lote_codigo: str | None = None
    quantidade_sistema: int
    quantidade_contada: int
    diferenca: int
    valor_diferenca: float


class ConciliacaoOut(BaseModel):
    inventario_id: int
    inventario_nome: str
    itens: list[ConciliacaoItem]
    total_diferenca_qtd: int
    total_diferenca_valor: float
    itens_com_diferenca: int


class PushSubscription(BaseModel):
    endpoint: str
    keys: dict


class NotifPreferences(BaseModel):
    email_ruptura: bool = True
    email_stock_baixo: bool = True
    email_validade: bool = True
    email_pedido: bool = True
    push_ruptura: bool = False
    push_stock_baixo: bool = False
    push_validade: bool = False
    push_pedido: bool = False


class ExameBase(BaseModel):
    paciente: str | None = None
    tensao_arterial: str | None = None
    glicose: float | None = None
    tdr_malaria: str | None = None
    valor: float | None = None
    venda_id: int | None = None


class ExameCreate(ExameBase):
    pass


class ExameOut(ExameBase):
    id: int
    criado_em: datetime

    model_config = ConfigDict(from_attributes=True)


class NotifTestRequest(BaseModel):
    tipo: str = Field(..., pattern="^(ruptura|stock_baixo|validade_proxima|pedido_pendente)$")
    canal: str = Field(..., pattern="^(email|push|both)$")

class FornecedorBase(BaseModel):
    nome: str
    contacto: str | None = None
    endereco: str | None = None

class FornecedorCreate(FornecedorBase):
    pass

class FornecedorOut(FornecedorBase):
    id: int
    criado_em: datetime
    model_config = ConfigDict(from_attributes=True)


class ClienteBase(BaseModel):
    nome: str
    contacto: str | None = None
    endereco: str | None = None

class ClienteCreate(ClienteBase):
    pass

class ClienteOut(ClienteBase):
    id: int
    criado_em: datetime
    model_config = ConfigDict(from_attributes=True)

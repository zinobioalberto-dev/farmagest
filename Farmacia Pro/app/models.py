from datetime import date, datetime
from sqlalchemy import (
    Boolean,
    Column,
    Date,
    DateTime,
    Float,
    ForeignKey,
    func,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.database import Base


class Produto(Base):
    __tablename__ = "produtos"

    id = Column(Integer, primary_key=True, index=True)
    sku = Column(String(50), unique=True, nullable=False, index=True)
    nome = Column(String(150), nullable=False, index=True)
    categoria = Column(String(80), default="Geral", nullable=False)
    preco_venda = Column(Float, nullable=False)
    stock_minimo = Column(Integer, default=10, nullable=False)
    requer_receita = Column(Boolean, default=False, nullable=False)
    ativo = Column(Boolean, default=True, nullable=False)

    lotes = relationship("Lote", back_populates="produto", cascade="all, delete-orphan")


class Lote(Base):
    __tablename__ = "lotes"

    id = Column(Integer, primary_key=True, index=True)
    produto_id = Column(Integer, ForeignKey("produtos.id"), nullable=False, index=True)
    codigo_lote = Column(String(80), nullable=False)
    data_validade = Column(Date, nullable=False, index=True)
    quantidade = Column(Integer, default=0, nullable=False)
    custo_unitario = Column(Float, default=0.0, nullable=False)
    criado_em = Column(DateTime, default=datetime.utcnow, nullable=False)

    produto = relationship("Produto", back_populates="lotes")
    movimentos = relationship("MovimentoStock", back_populates="lote")


class MovimentoStock(Base):
    __tablename__ = "movimentos_stock"

    id = Column(Integer, primary_key=True, index=True)
    lote_id = Column(Integer, ForeignKey("lotes.id"), nullable=False, index=True)
    tipo = Column(String(30), nullable=False)  # ENTRADA | VENDA | AJUSTE_INVENTARIO | ENCOMENDA
    quantidade = Column(Integer, nullable=False)  # positivo = entrada, negativo = saída
    observacao = Column(Text, nullable=True)
    criado_em = Column(DateTime, default=datetime.utcnow, nullable=False)

    lote = relationship("Lote", back_populates="movimentos")


class Venda(Base):
    __tablename__ = "vendas"

    id = Column(Integer, primary_key=True, index=True)
    cliente_nome = Column(String(120), default="Consumidor Final", nullable=False)
    forma_pagamento = Column(String(50), default="Numerário", nullable=False)
    origem = Column(String(30), default="BALCAO", nullable=False)  # BALCAO | ENCOMENDA_ONLINE
    total = Column(Float, nullable=False)
    exame_id = Column(Integer, ForeignKey("exames.id"), nullable=True, index=True)
    criado_em = Column(DateTime, default=datetime.utcnow, nullable=False)

    itens = relationship("ItemVenda", back_populates="venda", cascade="all, delete-orphan")
    exame = relationship("Exame", back_populates="venda", uselist=False)


class ItemVenda(Base):
    __tablename__ = "itens_venda"

    id = Column(Integer, primary_key=True, index=True)
    venda_id = Column(Integer, ForeignKey("vendas.id"), nullable=False, index=True)
    produto_id = Column(Integer, ForeignKey("produtos.id"), nullable=False, index=True)
    lote_id = Column(Integer, ForeignKey("lotes.id"), nullable=False)
    quantidade = Column(Integer, nullable=False)
    preco_unitario = Column(Float, nullable=False)
    subtotal = Column(Float, nullable=False)

    venda = relationship("Venda", back_populates="itens")


class EncomendaCliente(Base):
    __tablename__ = "encomendas_clientes"

    id = Column(Integer, primary_key=True, index=True)
    cliente_nome = Column(String(120), nullable=False)
    contacto = Column(String(80), nullable=False)
    endereco_entrega = Column(String(255), nullable=False)
    modalidade = Column(String(30), default="ENTREGA", nullable=False)  # ENTREGA | LEVANTAMENTO
    observacoes = Column(Text, nullable=True)
    status = Column(
        String(30), default="PENDENTE", nullable=False
    )  # PENDENTE | EM_SEPARACAO | PRONTO | CONCLUIDA | CANCELADA
    total_estimado = Column(Float, default=0.0, nullable=False)
    venda_id = Column(Integer, ForeignKey("vendas.id"), nullable=True)
    criado_em = Column(DateTime, default=datetime.utcnow, nullable=False)
    receita_arquivo = Column(String(255), nullable=True)

    itens = relationship(
        "ItemEncomenda", back_populates="encomenda", cascade="all, delete-orphan"
    )


class ItemEncomenda(Base):
    __tablename__ = "itens_encomenda"

    id = Column(Integer, primary_key=True, index=True)
    encomenda_id = Column(Integer, ForeignKey("encomendas_clientes.id"), nullable=False, index=True)
    produto_id = Column(Integer, ForeignKey("produtos.id"), nullable=False, index=True)
    quantidade = Column(Integer, nullable=False)
    preco_unitario = Column(Float, nullable=False)
    subtotal = Column(Float, nullable=False)

    encomenda = relationship("EncomendaCliente", back_populates="itens")


class InventarioRegisto(Base):
    __tablename__ = "inventario_registos"

    id = Column(Integer, primary_key=True, index=True)
    lote_id = Column(Integer, ForeignKey("lotes.id"), nullable=False, index=True)
    stock_sistema = Column(Integer, nullable=False)
    stock_contado = Column(Integer, nullable=False)
    diferenca = Column(Integer, nullable=False)
    motivo = Column(String(255), nullable=False)
    criado_em = Column(DateTime, default=datetime.utcnow, nullable=False)


class Alerta(Base):
    __tablename__ = "alertas"

    id = Column(Integer, primary_key=True, index=True)
    tipo = Column(String(40), nullable=False, index=True)  # STOCK_BAIXO | VALIDADE_PROXIMA | LOTE_VENCIDO | NOVA_ENCOMENDA
    chave_unica = Column(String(160), unique=True, nullable=True)
    mensagem = Column(Text, nullable=False)
    lido = Column(Boolean, default=False, nullable=False)
    criado_em = Column(DateTime, default=datetime.utcnow, nullable=False)

# app/models.py (adicione esta classe)
class Utilizador(Base):
    __tablename__ = "utilizadores"

    id = Column(Integer, primary_key=True, index=True)
    nome = Column(String(120), nullable=False)
    email = Column(String(150), unique=True, nullable=False, index=True)
    senha_hash = Column(String(255), nullable=False)
    perfil = Column(String(30), default="CLIENTE", nullable=False)  # ADMINISTRADOR | CAIXA | CLIENTE
    ativo = Column(Boolean, default=True, nullable=False)    

class Fornecedor(Base):
    __tablename__ = "fornecedores"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    nome: Mapped[str] = mapped_column(String(150), nullable=False)
    contacto: Mapped[str | None] = mapped_column(String(80))
    endereco: Mapped[str | None] = mapped_column(String(255))
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Exame(Base):
    __tablename__ = "exames"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    paciente: Mapped[str | None] = mapped_column(String(150))
    tensao_arterial: Mapped[str | None] = mapped_column(String(20))
    glicose: Mapped[float | None] = mapped_column(Float)
    tdr_malaria: Mapped[str | None] = mapped_column(String(20))
    valor: Mapped[float | None] = mapped_column(Float)
    venda_id: Mapped[int | None] = mapped_column(ForeignKey("vendas.id"), nullable=True)
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    venda: Mapped["Venda | None"] = relationship(back_populates="exame")


class Cliente(Base):
    __tablename__ = "clientes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    nome: Mapped[str] = mapped_column(String(150), nullable=False)
    contacto: Mapped[str | None] = mapped_column(String(80))
    endereco: Mapped[str | None] = mapped_column(String(255))
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

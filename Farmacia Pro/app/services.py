from datetime import date, timedelta
from typing import List, Optional, Tuple

from sqlalchemy.orm import Session

from app.config import settings
from app.models import (
    Alerta,
    Categoria,
    EncomendaCliente,
    InventarioRegisto,
    ItemVenda,
    Lote,
    MovimentoStock,
    Produto,
    Venda,
)


def obter_ou_criar_categoria(
    db: Session, categoria_id: Optional[int] = None, nome_categoria: Optional[str] = None
) -> Optional[Categoria]:
    if categoria_id is not None:
        cat = db.query(Categoria).filter(Categoria.id == categoria_id).first()
        if not cat:
            raise ValueError(f"Categoria #{categoria_id} não encontrada.")
        return cat

    nome_limpo = (nome_categoria or "Geral").strip()
    if not nome_limpo:
        nome_limpo = "Geral"

    cat = db.query(Categoria).filter(Categoria.nome.ilike(nome_limpo)).first()
    if not cat:
        cat = Categoria(nome=nome_limpo)
        db.add(cat)
        db.flush()
    return cat


def nome_categoria_produto(produto: Produto) -> str:
    if produto.categoria_obj:
        return produto.categoria_obj.nome
    return "Geral"


def obter_stock_produto(db: Session, produto_id: int) -> int:
    hoje = date.today()
    lotes = (
        db.query(Lote)
        .filter(Lote.produto_id == produto_id, Lote.quantidade > 0, Lote.data_validade >= hoje)
        .all()
    )
    return sum(lote.quantidade for lote in lotes)


def registrar_alerta_se_nao_existe(db: Session, tipo: str, chave_unica: str, mensagem: str) -> None:
    existente = db.query(Alerta).filter(Alerta.chave_unica == chave_unica, Alerta.lido == False).first()
    if not existente:
        db.add(Alerta(tipo=tipo, chave_unica=chave_unica, mensagem=mensagem, lido=False))


def verificar_alertas(db: Session) -> None:
    hoje = date.today()
    limite_validade = hoje + timedelta(days=settings.ALERTA_DIAS_VALIDADE)

    produtos = db.query(Produto).filter(Produto.ativo == True).all()
    for produto in produtos:
        stock_atual = obter_stock_produto(db, produto.id)
        if stock_atual <= produto.stock_minimo:
            registrar_alerta_se_nao_existe(
                db=db,
                tipo="STOCK_BAIXO",
                chave_unica=f"stock_baixo:{produto.id}:{stock_atual}",
                mensagem=(
                    f"Stock baixo: '{produto.nome}' (SKU {produto.sku}) tem {stock_atual} un. "
                    f"(mínimo: {produto.stock_minimo})."
                ),
            )

    lotes = db.query(Lote).filter(Lote.quantidade > 0).all()
    for lote in lotes:
        produto_nome = lote.produto.nome if lote.produto else f"Produto #{lote.produto_id}"
        if lote.data_validade < hoje:
            registrar_alerta_se_nao_existe(
                db=db,
                tipo="LOTE_VENCIDO",
                chave_unica=f"vencido:{lote.id}",
                mensagem=(
                    f"Lote vencido: '{produto_nome}' — Lote {lote.codigo_lote} "
                    f"venceu em {lote.data_validade} ({lote.quantidade} un. em stock)."
                ),
            )
        elif lote.data_validade <= limite_validade:
            dias_restantes = (lote.data_validade - hoje).days
            registrar_alerta_se_nao_existe(
                db=db,
                tipo="VALIDADE_PROXIMA",
                chave_unica=f"validade:{lote.id}:{dias_restantes}",
                mensagem=(
                    f"Validade próxima: '{produto_nome}' — Lote {lote.codigo_lote} "
                    f"vence em {dias_restantes} dia(s) ({lote.data_validade}), {lote.quantidade} un."
                ),
            )

    db.commit()


def baixar_stock_fefo(
    db: Session,
    produto_id: int,
    quantidade_solicitada: int,
    tipo_movimento: str,
    observacao: str,
) -> List[Tuple[Lote, int]]:
    hoje = date.today()
    lotes_disponiveis = (
        db.query(Lote)
        .filter(
            Lote.produto_id == produto_id,
            Lote.quantidade > 0,
            Lote.data_validade >= hoje,
        )
        .order_by(Lote.data_validade.asc(), Lote.id.asc())
        .all()
    )

    total_disponivel = sum(l.quantidade for l in lotes_disponiveis)
    produto = db.query(Produto).filter(Produto.id == produto_id).first()
    nome_prod = produto.nome if produto else f"ID {produto_id}"

    if total_disponivel < quantidade_solicitada:
        raise ValueError(
            f"Stock insuficiente para '{nome_prod}'. Disponível: {total_disponivel}, "
            f"solicitado: {quantidade_solicitada}."
        )

    restante = quantidade_solicitada
    alocacoes: List[Tuple[Lote, int]] = []

    for lote in lotes_disponiveis:
        if restante == 0:
            break
        retirar = min(lote.quantidade, restante)
        lote.quantidade -= retirar
        restante -= retirar

        db.add(
            MovimentoStock(
                lote_id=lote.id,
                tipo=tipo_movimento,
                quantidade=-retirar,
                observacao=observacao,
            )
        )
        alocacoes.append((lote, retirar))

    return alocacoes


def executar_venda(
    db: Session,
    itens_input: List[Tuple[int, int]],
    cliente_nome: str = "Consumidor Final",
    forma_pagamento: str = "Numerário",
    origem: str = "BALCAO",
) -> Venda:
    venda = Venda(
        cliente_nome=cliente_nome,
        forma_pagamento=forma_pagamento,
        origem=origem,
        total=0.0,
    )
    db.add(venda)
    db.flush()

    total_venda = 0.0

    for produto_id, quantidade in itens_input:
        produto = db.query(Produto).filter(Produto.id == produto_id, Produto.ativo == True).first()
        if not produto:
            raise ValueError(f"Produto #{produto_id} não encontrado ou inativo.")

        alocacoes = baixar_stock_fefo(
            db=db,
            produto_id=produto.id,
            quantidade_solicitada=quantidade,
            tipo_movimento="VENDA",
            observacao=f"Venda #{venda.id} ({origem})",
        )

        for lote, qtd_retirada in alocacoes:
            subtotal = round(qtd_retirada * produto.preco_venda, 2)
            total_venda += subtotal
            db.add(
                ItemVenda(
                    venda_id=venda.id,
                    produto_id=produto.id,
                    lote_id=lote.id,
                    quantidade=qtd_retirada,
                    preco_unitario=produto.preco_venda,
                    subtotal=subtotal,
                )
            )

    venda.total = round(total_venda, 2)
    db.commit()
    db.refresh(venda)
    verificar_alertas(db)
    return venda


def aplicar_ajuste_inventario(
    db: Session, lote_id: int, stock_contado: int, motivo: str
) -> InventarioRegisto:
    lote = db.query(Lote).filter(Lote.id == lote_id).first()
    if not lote:
        raise ValueError(f"Lote #{lote_id} não encontrado.")

    stock_sistema = lote.quantidade
    diferenca = stock_contado - stock_sistema

    registo = InventarioRegisto(
        lote_id=lote.id,
        stock_sistema=stock_sistema,
        stock_contado=stock_contado,
        diferenca=diferenca,
        motivo=motivo,
    )
    db.add(registo)

    lote.quantidade = stock_contado
    if diferenca != 0:
        db.add(
            MovimentoStock(
                lote_id=lote.id,
                tipo="AJUSTE_INVENTARIO",
                quantidade=diferenca,
                observacao=f"Inventário: {motivo}",
            )
        )

    db.commit()
    db.refresh(registo)
    verificar_alertas(db)
    return registo


def atualizar_status_encomenda(
    db: Session, encomenda_id: int, novo_status: str, forma_pagamento: str = "Pagamento na Entrega"
) -> EncomendaCliente:
    status_validos = {"PENDENTE", "EM_SEPARACAO", "PRONTO", "CONCLUIDA", "CANCELADA"}
    if novo_status not in status_validos:
        raise ValueError(f"Status inválido: {novo_status}")

    encomenda = db.query(EncomendaCliente).filter(EncomendaCliente.id == encomenda_id).first()
    if not encomenda:
        raise ValueError(f"Encomenda #{encomenda_id} não encontrada.")

    if novo_status == "CONCLUIDA" and encomenda.venda_id is None:
        itens_tupla = [(item.produto_id, item.quantidade) for item in encomenda.itens]
        venda = executar_venda(
            db=db,
            itens_input=itens_tupla,
            cliente_nome=encomenda.cliente_nome,
            forma_pagamento=forma_pagamento,
            origem="ENCOMENDA_ONLINE",
        )
        encomenda.venda_id = venda.id

    encomenda.status = novo_status
    db.commit()
    db.refresh(encomenda)
    return encomenda


# Auth helpers
def hash_senha(senha: str) -> str:
    from passlib.context import CryptContext

    ctx = CryptContext(schemes=["bcrypt"], deprecated="auto")
    return ctx.hash(senha)


def verificar_senha(senha: str, senha_hash: str) -> bool:
    from passlib.context import CryptContext

    ctx = CryptContext(schemes=["bcrypt"], deprecated="auto")
    return ctx.verify(senha, senha_hash)


def criar_sessao(utilizador_id: int) -> str:
    return f"session-{utilizador_id}"


def obter_utilizador_atual() -> None:
    return None


def seed_default_users(db: Session) -> None:
    from app.models import Utilizador

    if db.query(Utilizador).filter(Utilizador.email == "admin@farmacia.pro").first() is None:
        db.add(
            Utilizador(
                nome="Administrador",
                email="admin@farmacia.pro",
                senha_hash=hash_senha("admin"),
                perfil="ADMINISTRADOR",
            )
        )
        db.commit()

from pathlib import Path
from typing import List
import uvicorn
from fastapi import Depends, FastAPI, HTTPException, Header, Request
from fastapi.responses import HTMLResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session

from app.auth import criar_sessao, exigir_perfis, hash_senha, obter_utilizador_atual, verificar_senha
from app.config import settings
from app.database import Base, SessionLocal, engine, get_db
from app.models import (
    Alerta,
    Categoria,
    EncomendaCliente,
    InventarioRegisto,
    ItemEncomenda,
    Lote,
    MovimentoStock,
    Produto,
    Utilizador,
    Venda,
)
from app.schemas import (
    AlertaOut,
    CategoriaCreate,
    CategoriaOut,
    EncomendaCreate,
    EncomendaOut,
    EncomendaStatusUpdate,
    InventarioAjusteCreate,
    InventarioOut,
    ItemEncomendaOut,
    LoginRequest,
    LoteCreate,
    LoteOut,
    ProdutoCreate,
    ProdutoOut,
    RecuperarSenhaRequest,
    RedefinirSenhaRequest,
    RegisterRequest,
    TokenResponse,
    UserOut,
    VendaCreate,
    VendaOut,
)
from app.services import (
    aplicar_ajuste_inventario,
    atualizar_status_encomenda,
    executar_venda,
    nome_categoria_produto,
    obter_ou_criar_categoria,
    obter_stock_produto,
    registrar_alerta_se_nao_existe,
    verificar_alertas,
)

Base.metadata.create_all(bind=engine)

app = FastAPI(title=settings.APP_NAME, version="1.0.0")

from pathlib import Path

STATIC_DIR = Path(__file__).resolve().parent / "app" / "static"
if STATIC_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")
templates = Jinja2Templates(directory=str(Path(__file__).resolve().parent / "app" / "templates"))


def _serializar_produto(db: Session, produto: Produto) -> ProdutoOut:
    return ProdutoOut(
        id=produto.id,
        sku=produto.sku,
        nome=produto.nome,
        categoria_id=produto.categoria_id,
        categoria=nome_categoria_produto(produto),
        preco_venda=produto.preco_venda,
        stock_minimo=produto.stock_minimo,
        requer_receita=produto.requer_receita,
        ativo=produto.ativo,
        stock_total=obter_stock_produto(db, produto.id),
    )


@app.on_event("startup")
def on_startup():
    db = SessionLocal()
    try:
        from app.models import Utilizador
        from app.auth import hash_senha

        if db.query(Utilizador).count() == 0:
            db.add(
                Utilizador(
                    nome="Administrador",
                    email="admin@farmacia.pro",
                    senha_hash=hash_senha("admin"),
                    perfil="ADMINISTRADOR",
                )
            )
            db.commit()
        verificar_alertas(db)
    finally:
        db.close()


@app.get("/", response_class=HTMLResponse)
def painel_web(request: Request):
    return templates.TemplateResponse(request, "simple_index.html")


@app.post("/api/auth/registar", response_model=UserOut, status_code=201)
def registar_utilizador(payload: RegisterRequest, db: Session = Depends(get_db)):
    email_norm = payload.email.strip().lower()
    if db.query(Utilizador).filter(Utilizador.email == email_norm).first():
        raise HTTPException(status_code=400, detail="E-mail já registado.")

    user = Utilizador(
        nome=payload.nome.strip(),
        email=email_norm,
        senha_hash=hash_senha(payload.senha),
        perfil=payload.perfil.value,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@app.post("/api/auth/login", response_model=TokenResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    email_norm = payload.email.strip().lower()
    user = db.query(Utilizador).filter(Utilizador.email == email_norm).first()
    if not user or not verificar_senha(payload.senha, user.senha_hash):
        raise HTTPException(status_code=401, detail="Credenciais inválidas.")

    token = criar_sessao(user.id)
    return TokenResponse(
        access_token=token,
        token_type="bearer",
        perfil=user.perfil,
        nome=user.nome,
    )


@app.post("/api/auth/recuperar-senha")
def solicitar_recuperacao(payload: RecuperarSenhaRequest, db: Session = Depends(get_db)):
    from app.auth import gerar_codigo_recuperacao, enviar_email_recuperacao, MINUTOS_EXPIRACAO_RECUPERACAO

    email_norm = payload.email.strip().lower()
    user = db.query(Utilizador).filter(Utilizador.email == email_norm, Utilizador.ativo == True).first()

    resposta = {
        "mensagem": (
            f"Se o e-mail estiver registado, foi enviado um código de recuperação "
            f"válido por {MINUTOS_EXPIRACAO_RECUPERACAO} minutos."
        )
    }

    if user:
        codigo = gerar_codigo_recuperacao(email_norm)
        enviado_smtp, _ = enviar_email_recuperacao(email_norm, codigo)
        if not enviado_smtp:
            resposta["codigo_debug"] = codigo

    return resposta


@app.post("/api/auth/redefinir-senha")
def redefinir_senha(payload: RedefinirSenhaRequest, db: Session = Depends(get_db)):
    from app.auth import hash_senha, validar_e_consumir_codigo_recuperacao

    email_norm = payload.email.strip().lower()
    valido = validar_e_consumir_codigo_recuperacao(email_norm, payload.codigo)
    if not valido:
        raise HTTPException(status_code=400, detail="Código inválido ou expirado.")

    user = db.query(Utilizador).filter(Utilizador.email == email_norm, Utilizador.ativo == True).first()
    if not user:
        raise HTTPException(status_code=404, detail="Utilizador não encontrado.")

    user.senha_hash = hash_senha(payload.nova_senha)
    db.commit()
    return {"mensagem": "Senha redefinida com sucesso. Já pode fazer login."}


@app.post("/api/auth/logout")
def logout_sessao(authorization: str | None = Header(default=None)):
    from app.auth import revogar_sessao

    removida = revogar_sessao(authorization)
    if not removida:
        raise HTTPException(status_code=401, detail="Sessão não encontrada ou já encerrada.")
    return {"mensagem": "Sessão encerrada com sucesso."}


@app.post("/api/categorias", response_model=CategoriaOut, status_code=201)
def criar_categoria(
    payload: CategoriaCreate,
    db: Session = Depends(get_db),
    _user: Utilizador = Depends(exigir_perfis("ADMINISTRADOR", "CAIXA")),
):
    if db.query(Categoria).filter(Categoria.nome.ilike(payload.nome.strip())).first():
        raise HTTPException(status_code=400, detail="Categoria já existe.")
    cat = Categoria(nome=payload.nome.strip(), descricao=payload.descricao)
    db.add(cat)
    db.commit()
    db.refresh(cat)
    return cat


@app.get("/api/categorias", response_model=List[CategoriaOut])
def listar_categorias(db: Session = Depends(get_db)):
    return db.query(Categoria).order_by(Categoria.nome.asc()).all()


@app.post("/api/produtos", response_model=ProdutoOut, status_code=201)
def criar_produto(
    payload: ProdutoCreate,
    db: Session = Depends(get_db),
    _user: Utilizador = Depends(exigir_perfis("ADMINISTRADOR", "CAIXA")),
):
    if db.query(Produto).filter(Produto.sku == payload.sku.strip()).first():
        raise HTTPException(status_code=400, detail="Já existe um produto com este SKU.")

    try:
        cat = obter_ou_criar_categoria(db, payload.categoria_id, payload.categoria)
    except ValueError as exc:
        db.rollback()
        raise HTTPException(status_code=400, detail=str(exc))

    produto = Produto(
        sku=payload.sku.strip(),
        nome=payload.nome.strip(),
        categoria_id=cat.id if cat else None,
        preco_venda=payload.preco_venda,
        stock_minimo=payload.stock_minimo,
        requer_receita=payload.requer_receita,
    )
    db.add(produto)
    db.commit()
    db.refresh(produto)
    verificar_alertas(db)
    return _serializar_produto(db, produto)


@app.get("/api/produtos", response_model=List[ProdutoOut])
def listar_produtos(db: Session = Depends(get_db)):
    produtos = db.query(Produto).filter(Produto.ativo == True).order_by(Produto.nome).all()
    return [_serializar_produto(db, p) for p in produtos]


@app.post("/api/lotes", response_model=LoteOut, status_code=201)
def adicionar_lote(
    payload: LoteCreate,
    db: Session = Depends(get_db),
    _user: Utilizador = Depends(exigir_perfis("ADMINISTRADOR", "CAIXA")),
):
    produto = db.query(Produto).filter(Produto.id == payload.produto_id).first()
    if not produto:
        raise HTTPException(status_code=404, detail="Produto não encontrado.")

    lote = Lote(
        produto_id=payload.produto_id,
        codigo_lote=payload.codigo_lote,
        data_validade=payload.data_validade,
        quantidade=payload.quantidade,
        custo_unitario=payload.custo_unitario,
    )
    db.add(lote)
    db.flush()

    db.add(
        MovimentoStock(
            lote_id=lote.id,
            tipo="ENTRADA",
            quantidade=payload.quantidade,
            observacao=f"{payload.observacao or 'Entrada de lote'} (por {_user.nome})",
        )
    )
    db.commit()
    db.refresh(lote)
    verificar_alertas(db)

    return LoteOut(
        id=lote.id,
        produto_id=lote.produto_id,
        produto_nome=produto.nome,
        codigo_lote=lote.codigo_lote,
        data_validade=lote.data_validade,
        quantidade=lote.quantidade,
        custo_unitario=lote.custo_unitario,
    )


@app.get("/api/lotes", response_model=List[LoteOut])
def listar_lotes(db: Session = Depends(get_db)):
    lotes = db.query(Lote).order_by(Lote.data_validade.asc()).all()
    return [
        LoteOut(
            id=l.id,
            produto_id=l.produto_id,
            produto_nome=l.produto.nome if l.produto else None,
            codigo_lote=l.codigo_lote,
            data_validade=l.data_validade,
            quantidade=l.quantidade,
            custo_unitario=l.custo_unitario,
        )
        for l in lotes
    ]


@app.post("/api/vendas", response_model=VendaOut, status_code=201)
def criar_venda(
    payload: VendaCreate,
    db: Session = Depends(get_db),
    _user: Utilizador = Depends(exigir_perfis("ADMINISTRADOR", "CAIXA")),
):
    try:
        itens_tupla = [(item.produto_id, item.quantidade) for item in payload.itens]
        return executar_venda(
            db=db,
            itens_input=itens_tupla,
            cliente_nome=payload.cliente_nome,
            forma_pagamento=payload.forma_pagamento,
            origem="BALCAO",
        )
    except ValueError as exc:
        db.rollback()
        raise HTTPException(status_code=400, detail=str(exc))


@app.get("/api/vendas", response_model=List[VendaOut])
def listar_vendas(db: Session = Depends(get_db)):
    return db.query(Venda).order_by(Venda.id.desc()).all()


@app.post("/api/inventario/ajustar", response_model=InventarioOut, status_code=201)
def ajustar_inventario(
    payload: InventarioAjusteCreate,
    db: Session = Depends(get_db),
    _user: Utilizador = Depends(exigir_perfis("ADMINISTRADOR")),
):
    try:
        return aplicar_ajuste_inventario(
            db=db,
            lote_id=payload.lote_id,
            stock_contado=payload.stock_contado,
            motivo=f"{payload.motivo} [Resp.: {_user.nome}]",
        )
    except ValueError as exc:
        db.rollback()
        raise HTTPException(status_code=400, detail=str(exc))


@app.get("/api/inventario", response_model=List[InventarioOut])
def listar_inventario(db: Session = Depends(get_db)):
    return db.query(InventarioRegisto).order_by(InventarioRegisto.id.desc()).all()


@app.post("/api/encomendas", response_model=EncomendaOut, status_code=201)
def criar_encomenda(payload: EncomendaCreate, db: Session = Depends(get_db)):
    total_estimado = 0.0
    itens_objs = []

    for item in payload.itens:
        produto = db.query(Produto).filter(Produto.id == item.produto_id, Produto.ativo == True).first()
        if not produto:
            raise HTTPException(status_code=404, detail=f"Produto #{item.produto_id} não encontrado.")
        subtotal = round(item.quantidade * produto.preco_venda, 2)
        total_estimado += subtotal
        itens_objs.append(
            ItemEncomenda(
                produto_id=produto.id,
                quantidade=item.quantidade,
                preco_unitario=produto.preco_venda,
                subtotal=subtotal,
            )
        )

    encomenda = EncomendaCliente(
        cliente_nome=payload.cliente_nome,
        contacto=payload.contacto,
        endereco_entrega=payload.endereco_entrega,
        modalidade=payload.modalidade,
        observacoes=payload.observacoes,
        status="PENDENTE",
        total_estimado=round(total_estimado, 2),
        itens=itens_objs,
    )
    db.add(encomenda)
    db.flush()

    registrar_alerta_se_nao_existe(
        db=db,
        tipo="NOVA_ENCOMENDA",
        chave_unica=f"encomenda:{encomenda.id}",
        mensagem=(
            f"Nova encomenda #{encomenda.id} de {encomenda.cliente_nome} "
            f"({encomenda.contacto}) — Total estimado: {encomenda.total_estimado:.2f}."
        ),
    )

    db.commit()
    db.refresh(encomenda)
    return _serializar_encomenda(db, encomenda)


@app.get("/api/encomendas", response_model=List[EncomendaOut])
def listar_encomendas(db: Session = Depends(get_db)):
    encomendas = db.query(EncomendaCliente).order_by(EncomendaCliente.id.desc()).all()
    return [_serializar_encomenda(db, e) for e in encomendas]


@app.patch("/api/encomendas/{encomenda_id}/status", response_model=EncomendaOut)
def alterar_status_encomenda(
    encomenda_id: int,
    payload: EncomendaStatusUpdate,
    db: Session = Depends(get_db),
    _user: Utilizador = Depends(exigir_perfis("ADMINISTRADOR", "CAIXA")),
):
    try:
        encomenda = atualizar_status_encomenda(
            db=db,
            encomenda_id=encomenda_id,
            novo_status=payload.status,
            forma_pagamento=payload.forma_pagamento,
        )
        return _serializar_encomenda(db, encomenda)
    except ValueError as exc:
        db.rollback()
        raise HTTPException(status_code=400, detail=str(exc))


def _serializar_encomenda(db: Session, encomenda: EncomendaCliente) -> EncomendaOut:
    itens_out = []
    for i in encomenda.itens:
        prod = db.query(Produto).filter(Produto.id == i.produto_id).first()
        itens_out.append(
            ItemEncomendaOut(
                produto_id=i.produto_id,
                produto_nome=prod.nome if prod else None,
                quantidade=i.quantidade,
                preco_unitario=i.preco_unitario,
                subtotal=i.subtotal,
            )
        )
    return EncomendaOut(
        id=encomenda.id,
        cliente_nome=encomenda.cliente_nome,
        contacto=encomenda.contacto,
        endereco_entrega=encomenda.endereco_entrega,
        modalidade=encomenda.modalidade,
        observacoes=encomenda.observacoes,
        status=encomenda.status,
        total_estimado=encomenda.total_estimado,
        venda_id=encomenda.venda_id,
        criado_em=encomenda.criado_em,
        itens=itens_out,
    )


@app.get("/api/alertas", response_model=List[AlertaOut])
def listar_alertas(apenas_nao_lidos: bool = False, db: Session = Depends(get_db)):
    verificar_alertas(db)
    query = db.query(Alerta)
    if apenas_nao_lidos:
        query = query.filter(Alerta.lido == False)
    return query.order_by(Alerta.id.desc()).all()


@app.patch("/api/alertas/{alerta_id}/ler", response_model=AlertaOut)
def marcar_alerta_lido(
    alerta_id: int,
    db: Session = Depends(get_db),
    _user: Utilizador = Depends(exigir_perfis("ADMINISTRADOR", "CAIXA")),
):
    alerta = db.query(Alerta).filter(Alerta.id == alerta_id).first()
    if not alerta:
        raise HTTPException(status_code=404, detail="Alerta não encontrado.")
    alerta.lido = True
    db.commit()
    db.refresh(alerta)
    return alerta


@app.post("/api/login", response_model=TokenResponse)
def login_alias(payload: LoginRequest, db: Session = Depends(get_db)):
    return login(payload, db)


@app.post("/api/users", response_model=UserOut, status_code=201)
def criar_utilizador(
    data: dict,
    db: Session = Depends(get_db),
    _admin: Utilizador = Depends(exigir_perfis("ADMINISTRADOR")),
):
    nome = (data.get("nome") or "").strip()
    email = (data.get("email") or data.get("username") or "").strip().lower()
    senha = data.get("password") or data.get("senha") or ""
    perfil_raw = (data.get("role") or data.get("perfil") or "CAIXA").upper()
    perfil_map = {"ADMIN": "ADMINISTRADOR", "ADMINISTRADOR": "ADMINISTRADOR", "RECEPCAO": "CAIXA", "CAIXA": "CAIXA", "CLIENTE": "CLIENTE"}
    perfil = perfil_map.get(perfil_raw, perfil_raw)

    if not nome or not email or not senha:
        raise HTTPException(status_code=400, detail="Campos obrigatórios em falta.")
    if db.query(Utilizador).filter(Utilizador.email == email).first():
        raise HTTPException(status_code=409, detail="E-mail já registado.")

    user = Utilizador(nome=nome, email=email, senha_hash=hash_senha(senha), perfil=perfil)
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@app.get("/api/users", response_model=List[UserOut])
def listar_utilizadores(
    db: Session = Depends(get_db),
    _admin: Utilizador = Depends(exigir_perfis("ADMINISTRADOR")),
):
    return db.query(Utilizador).order_by(Utilizador.id).all()


@app.get("/manifest.json")
def manifest_json():
    return JSONResponse(
        {
            "name": settings.APP_NAME,
            "short_name": "Farmácia Pro",
            "start_url": "/",
            "display": "standalone",
        }
    )


@app.get("/sw.js")
def service_worker_js():
    return Response(
        content="self.addEventListener('install', () => self.skipWaiting());",
        media_type="application/javascript",
    )


if __name__ == "__main__":
    uvicorn.run("main:app", host=settings.APP_HOST, port=settings.APP_PORT, reload=True)

from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pydantic import BaseModel
from typing import Optional
import sqlite3

app = FastAPI(title="Gestão Clínica Odontológica - MVP")
app.mount("/static", StaticFiles(directory="app/static"), name="static")
DB_PATH = "clinica.db"


def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


@app.on_event("startup")
def init_db():
    with open("schema.sql", "r", encoding="utf-8") as f:
        sql_script = f.read()
    with get_conn() as conn:
        conn.executescript(sql_script)


class PacienteCreate(BaseModel):
    nome_completo: str
    data_nascimento: Optional[str] = None
    telefone: str
    email: Optional[str] = None
    tipo_paciente: str = "Novo"
    referido_por: Optional[str] = None
    seguradora_convenio: Optional[str] = None
    numero_apolice: Optional[str] = None
    observacoes: Optional[str] = None


class AgendamentoCreate(BaseModel):
    paciente_id: int
    profissional_id: Optional[int] = None
    cadeira: Optional[str] = "Cadeira 1"
    data_hora: str
    tipo_consulta: str
    hora_preferida: Optional[str] = None
    status: str = "Agendado"
    notas: Optional[str] = None


class OdontogramaItemCreate(BaseModel):
    paciente_id: int
    dente_fdi: int
    face: str
    procedimento: str
    status: str = "Planejado"
    valor_mzn: float = 0.0


class LancamentoCreate(BaseModel):
    paciente_id: Optional[int] = None
    descricao: str
    tipo: str
    metodo_pagamento: Optional[str] = "Numerario"
    valor_mzn: float
    status: str = "Pago"


@app.post("/pacientes", status_code=201)
def criar_paciente(p: PacienteCreate):
    with get_conn() as conn:
        cur = conn.execute(
            """
            INSERT INTO pacientes (
                nome_completo, data_nascimento, telefone, email,
                tipo_paciente, referido_por, seguradora_convenio, numero_apolice, observacoes
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                p.nome_completo, p.data_nascimento, p.telefone, p.email,
                p.tipo_paciente, p.referido_por, p.seguradora_convenio, p.numero_apolice, p.observacoes
            ),
        )
        return {"id": cur.lastrowid, "mensagem": "Paciente cadastrado com sucesso"}


@app.get("/pacientes")
def listar_pacientes():
    with get_conn() as conn:
        rows = conn.execute("SELECT * FROM pacientes ORDER BY id DESC").fetchall()
        return [dict(r) for r in rows]


@app.post("/agendamentos", status_code=201)
def criar_agendamento(a: AgendamentoCreate):
    with get_conn() as conn:
        paciente = conn.execute("SELECT id FROM pacientes WHERE id = ?", (a.paciente_id,)).fetchone()
        if not paciente:
            raise HTTPException(status_code=404, detail="Paciente não encontrado")
        cur = conn.execute(
            """
            INSERT INTO agendamentos (
                paciente_id, profissional_id, cadeira, data_hora,
                tipo_consulta, hora_preferida, status, notas
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                a.paciente_id, a.profissional_id, a.cadeira, a.data_hora,
                a.tipo_consulta, a.hora_preferida, a.status, a.notas
            ),
        )
        return {"id": cur.lastrowid, "mensagem": "Consulta agendada"}


@app.get("/agendamentos")
def listar_agendamentos():
    with get_conn() as conn:
        rows = conn.execute(
            """
            SELECT ag.*, p.nome_completo AS paciente_nome, p.telefone
            FROM agendamentos ag
            JOIN pacientes p ON p.id = ag.paciente_id
            ORDER BY ag.data_hora ASC
            """
        ).fetchall()
        return [dict(r) for r in rows]


@app.post("/odontograma", status_code=201)
def adicionar_item_odontograma(item: OdontogramaItemCreate):
    with get_conn() as conn:
        cur = conn.execute(
            """
            INSERT INTO odontograma_itens (
                paciente_id, dente_fdi, face, procedimento, status, valor_mzn
            ) VALUES (?, ?, ?, ?, ?, ?)
            """,
            (item.paciente_id, item.dente_fdi, item.face, item.procedimento, item.status, item.valor_mzn),
        )
        return {"id": cur.lastrowid, "mensagem": "Item adicionado ao odontograma"}


@app.get("/odontograma/{paciente_id}")
def ver_odontograma(paciente_id: int):
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT * FROM odontograma_itens WHERE paciente_id = ? ORDER BY dente_fdi ASC",
            (paciente_id,),
        ).fetchall()
        total_planejado = sum(r["valor_mzn"] for r in rows if r["status"] != "Cancelado")
        return {"paciente_id": paciente_id, "total_mzn": total_planejado, "itens": [dict(r) for r in rows]}


@app.post("/financeiro", status_code=201)
def criar_lancamento(l: LancamentoCreate):
    with get_conn() as conn:
        cur = conn.execute(
            """
            INSERT INTO lancamentos_financeiros (
                paciente_id, descricao, tipo, metodo_pagamento, valor_mzn, status
            ) VALUES (?, ?, ?, ?, ?, ?)
            """,
            (l.paciente_id, l.descricao, l.tipo, l.metodo_pagamento, l.valor_mzn, l.status),
        )
        return {"id": cur.lastrowid, "mensagem": "Lançamento financeiro registrado"}


@app.get("/")
def serve_ui():
    return FileResponse("app/static/index.html")

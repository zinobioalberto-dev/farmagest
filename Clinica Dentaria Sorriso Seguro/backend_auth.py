import base64
import hashlib
import hmac
import json
import os
import secrets
import shutil
import sqlite3
from datetime import datetime, timedelta, timezone
from enum import Enum
from typing import Callable, List, Optional

from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

try:
    import jwt as pyjwt
    TEM_PYJWT = True
except ImportError:
    TEM_PYJWT = False


SECRET_KEY = os.getenv("CLINICA_JWT_SECRET", "alterar-esta-chave-secreta-em-producao-2026")
ACCESS_TOKEN_EXPIRE_MINUTES = 60 * 8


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
    criado_em: Optional[str] = None
    atualizado_em: Optional[str] = None


TokenResponse.model_rebuild()


def gerar_hash_senha(senha: str) -> str:
    salt = secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac("sha256", senha.encode("utf-8"), salt.encode("utf-8"), 120_000)
    return f"{salt}${dk.hex()}"


def verificar_senha(senha_plana: str, senha_hash: str) -> bool:
    try:
        salt, hex_esperado = senha_hash.split("$", 1)
    except ValueError:
        return False
    dk_atual = hashlib.pbkdf2_hmac("sha256", senha_plana.encode("utf-8"), salt.encode("utf-8"), 120_000)
    return hmac.compare_digest(dk_atual.hex(), hex_esperado)


def _b64_encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("utf-8")


def _b64_decode(txt: str) -> bytes:
    padding = "=" * (-len(txt) % 4)
    return base64.urlsafe_b64decode((txt + padding).encode("utf-8"))


def criar_access_token(user_id: int, email: str, role: str, expires_minutes: int = ACCESS_TOKEN_EXPIRE_MINUTES) -> str:
    exp_dt = datetime.now(timezone.utc) + timedelta(minutes=expires_minutes)
    payload = {
        "sub": str(user_id),
        "email": email,
        "role": role,
        "exp": int(exp_dt.timestamp()),
    }
    if TEM_PYJWT:
        return pyjwt.encode(payload, SECRET_KEY, algorithm="HS256")

    header = _b64_encode(json.dumps({"alg": "HS256", "typ": "JWT"}).encode("utf-8"))
    body = _b64_encode(json.dumps(payload).encode("utf-8"))
    assinatura = hmac.new(
        SECRET_KEY.encode("utf-8"), f"{header}.{body}".encode("utf-8"), hashlib.sha256
    ).digest()
    return f"{header}.{body}.{_b64_encode(assinatura)}"


def decodificar_access_token(token: str) -> dict:
    if TEM_PYJWT:
        try:
            return pyjwt.decode(token, SECRET_KEY, algorithms=["HS256"])
        except Exception as exc:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Token inválido ou expirado.",
                headers={"WWW-Authenticate": "Bearer"},
            ) from exc

    try:
        partes = token.split(".")
        if len(partes) != 3:
            raise ValueError("Formato de token inválido.")
        header_b64, body_b64, sig_b64 = partes
        sig_esperada = hmac.new(
            SECRET_KEY.encode("utf-8"), f"{header_b64}.{body_b64}".encode("utf-8"), hashlib.sha256
        ).digest()
        if not hmac.compare_digest(_b64_encode(sig_esperada), sig_b64):
            raise ValueError("Assinatura inválida.")
        payload = json.loads(_b64_decode(body_b64).decode("utf-8"))
        if int(payload.get("exp", 0)) < int(datetime.now(timezone.utc).timestamp()):
            raise ValueError("Token expirado.")
        return payload
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token inválido ou expirado.",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc


class BancoDadosDental:
    def __init__(self, db_name: str = "clinica_dental.db"):
        self.db_name = db_name
        self.conn = sqlite3.connect(self.db_name, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self.criar_tabelas()

    def criar_tabelas(self):
        cursor = self.conn.cursor()
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS usuarios (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                nome TEXT NOT NULL,
                email TEXT UNIQUE NOT NULL,
                telefone TEXT,
                role TEXT NOT NULL DEFAULT 'recepcao',
                cro_ou_registro TEXT,
                ativo INTEGER NOT NULL DEFAULT 1,
                hashed_password TEXT NOT NULL,
                criado_em TEXT NOT NULL,
                atualizado_em TEXT NOT NULL
            )
        """)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS pacientes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                codigo TEXT UNIQUE,
                nome TEXT NOT NULL,
                telefone TEXT,
                data_nasc TEXT,
                alergias TEXT
            )
        """)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS odontograma (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                paciente_id INTEGER,
                dente INTEGER,
                status TEXT,
                procedimento TEXT,
                valor REAL DEFAULT 0.0,
                FOREIGN KEY(paciente_id) REFERENCES pacientes(id),
                UNIQUE(paciente_id, dente)
            )
        """)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS agenda (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                data_consulta TEXT NOT NULL,
                hora_consulta TEXT NOT NULL,
                paciente_nome TEXT NOT NULL,
                telefone TEXT,
                profissional TEXT,
                procedimento TEXT,
                status TEXT DEFAULT 'Agendado',
                observacoes TEXT
            )
        """)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS estoque (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                codigo TEXT UNIQUE,
                material TEXT NOT NULL,
                categoria TEXT,
                unidade TEXT DEFAULT 'un',
                quantidade INTEGER DEFAULT 0,
                estoque_minimo INTEGER DEFAULT 5,
                data_atualizacao TEXT
            )
        """)
        self.conn.commit()
        self._seed_admin_inicial()
        self._seed_estoque_inicial()
        self._garantir_fase3_tabelas()

    def _garantir_fase3_tabelas(self):
        cur = self.conn.cursor()
        cur.execute("""
            CREATE TABLE IF NOT EXISTS tabela_precos (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                procedimento TEXT NOT NULL UNIQUE,
                descricao TEXT,
                preco REAL NOT NULL,
                moeda TEXT NOT NULL DEFAULT 'MT',
                ativo INTEGER NOT NULL DEFAULT 1
            )
        """)
        cur.execute("""
            CREATE TABLE IF NOT EXISTS pagamentos (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                paciente_id INTEGER NOT NULL,
                numero_recibo TEXT UNIQUE,
                data_hora TEXT NOT NULL,
                valor_pago REAL NOT NULL,
                metodo_pagamento TEXT NOT NULL,
                observacoes TEXT,
                recebido_por TEXT NOT NULL,
                FOREIGN KEY(paciente_id) REFERENCES pacientes(id) ON DELETE CASCADE
            )
        """)
        cur.execute("""
            CREATE TABLE IF NOT EXISTS config_clinica (
                id INTEGER PRIMARY KEY CHECK (id = 1),
                idioma TEXT NOT NULL DEFAULT 'pt',
                moeda TEXT NOT NULL DEFAULT 'MT'
            )
        """)
        cur.execute("INSERT OR IGNORE INTO config_clinica (id, idioma, moeda) VALUES (1, 'pt', 'MT')")
        # Preenche precos padrao apenas se a tabela estiver vazia
        cur.execute("SELECT COUNT(*) AS total FROM tabela_precos")
        if cur.fetchone()["total"] == 0:
            padroes = [
                ("Consulta de Avaliação", "Avaliação clínica e tratamento inicial", 50.0),
                ("Limpeza (Higienização)", "Limpeza odontológica profissional", 120.0),
                ("Radiografia", "Radiografia intra-oral", 80.0),
                ("Restauração", "Restauração composta (1 dente)", 350.0),
                ("Endodontia (Tratamento de Canal)", "Tratamento endodôntico", 900.0),
                ("Extração Simples", "Extração de dente simples", 250.0),
                ("Extração Cirúrgica", "Extração cirúrgica", 600.0),
                ("Ortopedia / Aparelho", "Procedimento ortodôntico", 1200.0),
                ("Implantes", "Instalação de implante (inclui cirurgia)", 2500.0),
                ("Protesio / Ponte", "Protese / ponte fixa", 1800.0),
            ]
            for proc, desc, preco in padroes:
                cur.execute(
                    "INSERT INTO tabela_precos (procedimento, descricao, preco, moeda, ativo) VALUES (?, ?, ?, 'MT', 1)",
                    (proc, desc, preco),
                )
        self.conn.commit()

    def obter_config(self) -> dict:
        cur = self.conn.cursor()
        cur.execute("SELECT * FROM config_clinica WHERE id = 1")
        row = cur.fetchone()
        if not row:
            return {"idioma": "pt", "moeda": "MT"}
        return {"idioma": row["idioma"], "moeda": row["moeda"]}

    def salvar_config(self, idioma: str, moeda: str) -> None:
        cur = self.conn.cursor()
        cur.execute(
            "UPDATE config_clinica SET idioma = ?, moeda = ? WHERE id = 1",
            (idioma or "pt", (moeda or "MT").strip().upper() or "MT"),
        )
        self.conn.commit()

    def obter_precos(self) -> list:
        cur = self.conn.cursor()
        cur.execute(
            "SELECT id, procedimento, descricao, preco, moeda, ativo FROM tabela_precos WHERE ativo = 1 ORDER BY procedimento ASC"
        )
        return [tuple(r) for r in cur.fetchall()]

    def salvar_preco_procedimento(self, procedimento: str, descricao: str, preco: float, moeda: str = "MT"):
        cur = self.conn.cursor()
        cur.execute(
            """
            INSERT INTO tabela_precos (procedimento, descricao, preco, moeda, ativo)
            VALUES (?, ?, ?, ?, 1)
            ON CONFLICT(procedimento) DO UPDATE SET
                descricao = excluded.descricao,
                preco = excluded.preco,
                moeda = excluded.moeda,
                ativo = 1
            """,
            (procedimento.strip(), (descricao or "").strip(), float(preco), (moeda or "MT").strip().upper() or "MT"),
        )
        self.conn.commit()

    def registrar_pagamento(self, paciente_id, valor_pago, metodo_pagamento, observacoes="", ator=None) -> str:
        cur = self.conn.cursor()
        cur.execute("SELECT id FROM pacientes WHERE id = ?", (paciente_id,))
        if not cur.fetchone():
            raise ValueError("Paciente não encontrado.")
        val = round(float(valor_pago), 2)
        if val <= 0:
            raise ValueError("O valor do pagamento deve ser maior que zero.")
        agora = datetime.now().strftime("%d/%m/%Y %H:%M")
        ano = datetime.now().strftime("%Y")
        cur.execute("SELECT COUNT(*) AS total FROM pagamentos")
        seq = int(cur.fetchone()["total"] or 0) + 1
        num_recibo = f"REC-{ano}-{seq:04d}"
        recebido_por = (ator.nome if ator else "Sistema")
        cur.execute(
            """
            INSERT INTO pagamentos (paciente_id, numero_recibo, data_hora, valor_pago, metodo_pagamento, observacoes, recebido_por)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (paciente_id, num_recibo, agora, val, (metodo_pagamento or "Numerário").strip(), (observacoes or "").strip(), recebido_por),
        )
        self.conn.commit()
        return num_recibo

    def obter_resumo_financeiro_paciente(self, paciente_id: int) -> dict:
        cur = self.conn.cursor()
        cur.execute("SELECT COALESCE(SUM(valor), 0.0) AS total FROM odontograma WHERE paciente_id = ?", (paciente_id,))
        orcado = round(float(cur.fetchone()["total"] or 0.0), 2)
        cur.execute("SELECT COALESCE(SUM(valor_pago), 0.0) AS total FROM pagamentos WHERE paciente_id = ?", (paciente_id,))
        pago = round(float(cur.fetchone()["total"] or 0.0), 2)
        return {"total_orcado": orcado, "total_pago": pago, "saldo_pendente": round(max(orcado - pago, 0.0), 2)}

    def listar_pagamentos_paciente(self, paciente_id: int):
        cur = self.conn.cursor()
        cur.execute(
            """
            SELECT id, data_hora, numero_recibo, valor_pago, metodo_pagamento, observacoes, recebido_por
            FROM pagamentos WHERE paciente_id = ? ORDER BY id DESC
            """,
            (paciente_id,),
        )
        return [tuple(r) for r in cur.fetchall()]

    def _seed_admin_inicial(self):
        cursor = self.conn.cursor()
        cursor.execute("SELECT COUNT(*) AS total FROM usuarios")
        if cursor.fetchone()["total"] == 0:
            agora = datetime.now().isoformat(timespec="seconds")
            cursor.execute(
                """
                INSERT INTO usuarios (nome, email, telefone, role, cro_ou_registro, ativo, hashed_password, criado_em, atualizado_em)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    "Administrador da Clínica",
                    "admin@clinica.com",
                    "",
                    RoleEnum.ADMIN.value,
                    None,
                    1,
                    gerar_hash_senha("Admin123"),
                    agora,
                    agora,
                ),
            )
            self.conn.commit()

    def _seed_estoque_inicial(self):
        cursor = self.conn.cursor()
        cursor.execute("SELECT COUNT(*) AS total FROM estoque")
        if cursor.fetchone()["total"] == 0:
            itens_iniciais = [
                ("MAT001", "Luvas de Procedimento (Caixa)", "Biossegurança", "cx", 15, 5),
                ("MAT002", "Anestésico Lidocaína 2% (Caixa)", "Fármacos", "cx", 4, 5),
                ("MAT003", "Resina Composta Fotopolimerizável", "Restauração", "un", 8, 3),
                ("MAT004", "Agulhas Gengivais Curtas (Caixa)", "Descartáveis", "cx", 6, 4),
                ("MAT005", "Máscaras Descartáveis (Caixa)", "Biossegurança", "cx", 3, 5),
            ]
            agora = datetime.now().strftime("%d/%m/%Y %H:%M")
            for cod, mat, cat, uni, qtd, min_qtd in itens_iniciais:
                cursor.execute(
                    """
                    INSERT INTO estoque (codigo, material, categoria, unidade, quantidade, estoque_minimo, data_atualizacao)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (cod, mat, cat, uni, qtd, min_qtd, agora),
                )
            self.conn.commit()

    def _row_to_user_out(self, row: sqlite3.Row) -> UserOut:
        return UserOut(
            id=row["id"],
            nome=row["nome"],
            email=row["email"],
            telefone=row["telefone"],
            role=RoleEnum(row["role"]),
            cro_ou_registro=row["cro_ou_registro"],
            ativo=bool(row["ativo"]),
            criado_em=row["criado_em"],
            atualizado_em=row["atualizado_em"],
        )

    def autenticar_usuario(self, email: str, password: str) -> Optional[UserOut]:
        cursor = self.conn.cursor()
        cursor.execute("SELECT * FROM usuarios WHERE lower(email) = lower(?)", (email.strip(),))
        row = cursor.fetchone()
        if not row or not row["ativo"]:
            return None
        if not verificar_senha(password, row["hashed_password"]):
            return None
        return self._row_to_user_out(row)

    def obter_usuario_por_id(self, user_id: int) -> Optional[UserOut]:
        cursor = self.conn.cursor()
        cursor.execute("SELECT * FROM usuarios WHERE id = ?", (user_id,))
        row = cursor.fetchone()
        return self._row_to_user_out(row) if row else None

    def criar_usuario(self, dados: UserCreate) -> UserOut:
        cursor = self.conn.cursor()
        cursor.execute("SELECT id FROM usuarios WHERE lower(email) = lower(?)", (dados.email,))
        if cursor.fetchone():
            raise ValueError("Já existe um usuário cadastrado com este e-mail.")
        agora = datetime.now().isoformat(timespec="seconds")
        cursor.execute(
            """
            INSERT INTO usuarios (nome, email, telefone, role, cro_ou_registro, ativo, hashed_password, criado_em, atualizado_em)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                dados.nome,
                str(dados.email).lower(),
                dados.telefone,
                dados.role.value,
                dados.cro_ou_registro,
                1 if dados.ativo else 0,
                gerar_hash_senha(dados.password),
                agora,
                agora,
            ),
        )
        self.conn.commit()
        user = self.obter_usuario_por_id(cursor.lastrowid)
        assert user is not None
        return user

    def excluir_usuario(self, user_id: int):
        cursor = self.conn.cursor()
        cursor.execute("DELETE FROM usuarios WHERE id = ?", (user_id,))
        self.conn.commit()

    def listar_usuarios(self) -> List[UserOut]:
        cursor = self.conn.cursor()
        cursor.execute("SELECT * FROM usuarios ORDER BY id ASC")
        return [self._row_to_user_out(r) for r in cursor.fetchall()]
    def adicionar_paciente(self, nome, telefone, data_nasc, alergias):
        cursor = self.conn.cursor()
        cursor.execute("SELECT COUNT(*) AS total FROM pacientes")
        total = cursor.fetchone()["total"] + 1
        codigo = f"PAC{total:03d}"
        cursor.execute(
            "INSERT INTO pacientes (codigo, nome, telefone, data_nasc, alergias) VALUES (?, ?, ?, ?, ?)",
            (codigo, nome, telefone, data_nasc, alergias),
        )
        self.conn.commit()
        return cursor.lastrowid, codigo

    def atualizar_paciente(self, paciente_id, nome, telefone, data_nasc, alergias):
        cursor = self.conn.cursor()
        cursor.execute(
            """
            UPDATE pacientes
            SET nome = ?, telefone = ?, data_nasc = ?, alergias = ?
            WHERE id = ?
            """,
            (nome, telefone, data_nasc, alergias, paciente_id),
        )
        self.conn.commit()

    def listar_pacientes(self, termo_busca=""):
        cursor = self.conn.cursor()
        termo = termo_busca.strip()
        if termo:
            like_termo = f"%{termo}%"
            cursor.execute(
                """
                SELECT id, codigo, nome, telefone, data_nasc, alergias
                FROM pacientes
                WHERE nome LIKE ? OR codigo LIKE ? OR telefone LIKE ?
                ORDER BY id DESC
                """,
                (like_termo, like_termo, like_termo),
            )
        else:
            cursor.execute(
                "SELECT id, codigo, nome, telefone, data_nasc, alergias FROM pacientes ORDER BY id DESC"
            )
        return [tuple(r) for r in cursor.fetchall()]

    def obter_paciente_por_id(self, paciente_id):
        cursor = self.conn.cursor()
        cursor.execute(
            "SELECT id, codigo, nome, telefone, data_nasc, alergias FROM pacientes WHERE id = ?",
            (paciente_id,),
        )
        row = cursor.fetchone()
        return tuple(row) if row else None

    def obter_odontograma(self, paciente_id):
        cursor = self.conn.cursor()
        cursor.execute(
            "SELECT dente, status, procedimento, valor FROM odontograma WHERE paciente_id = ? ORDER BY dente",
            (paciente_id,),
        )
        return {
            row["dente"]: {"status": row["status"], "procedimento": row["procedimento"], "valor": row["valor"] or 0.0}
            for row in cursor.fetchall()
        }

    def salvar_dente(self, paciente_id, dente, status, procedimento, valor):
        cursor = self.conn.cursor()
        cursor.execute("""
            INSERT INTO odontograma (paciente_id, dente, status, procedimento, valor)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(paciente_id, dente) DO UPDATE SET
                status = excluded.status,
                procedimento = excluded.procedimento,
                valor = excluded.valor
        """, (paciente_id, dente, status, procedimento, valor))
        self.conn.commit()

    def adicionar_consulta(self, data_consulta, hora_consulta, paciente_nome, telefone, profissional, procedimento, status, observacoes):
        cursor = self.conn.cursor()
        cursor.execute(
            """
            INSERT INTO agenda (data_consulta, hora_consulta, paciente_nome, telefone, profissional, procedimento, status, observacoes)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (data_consulta, hora_consulta, paciente_nome, telefone, profissional, procedimento, status, observacoes),
        )
        self.conn.commit()

    def listar_consultas(self, filtro_data=""):
        cursor = self.conn.cursor()
        if filtro_data.strip():
            cursor.execute(
                """
                SELECT id, data_consulta, hora_consulta, paciente_nome, telefone, profissional, procedimento, status, observacoes
                FROM agenda
                WHERE data_consulta LIKE ?
                ORDER BY data_consulta ASC, hora_consulta ASC
                """,
                (f"%{filtro_data.strip()}%",),
            )
        else:
            cursor.execute(
                """
                SELECT id, data_consulta, hora_consulta, paciente_nome, telefone, profissional, procedimento, status, observacoes
                FROM agenda
                ORDER BY id DESC
                """
            )
        return [tuple(r) for r in cursor.fetchall()]

    def atualizar_status_consulta(self, consulta_id, novo_status):
        cursor = self.conn.cursor()
        cursor.execute("UPDATE agenda SET status = ? WHERE id = ?", (novo_status, consulta_id))
        self.conn.commit()

    def excluir_consulta(self, consulta_id):
        cursor = self.conn.cursor()
        cursor.execute("DELETE FROM agenda WHERE id = ?", (consulta_id,))
        self.conn.commit()

    def adicionar_material(self, material, categoria, unidade, quantidade, estoque_minimo):
        cursor = self.conn.cursor()
        cursor.execute("SELECT COUNT(*) AS total FROM estoque")
        total = cursor.fetchone()["total"] + 1
        codigo = f"MAT{total:03d}"
        agora = datetime.now().strftime("%d/%m/%Y %H:%M")
        cursor.execute(
            """
            INSERT INTO estoque (codigo, material, categoria, unidade, quantidade, estoque_minimo, data_atualizacao)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (codigo, material, categoria, unidade, quantidade, estoque_minimo, agora),
        )
        self.conn.commit()
        return codigo

    def listar_estoque(self, apenas_baixo=False):
        cursor = self.conn.cursor()
        if apenas_baixo:
            cursor.execute(
                """
                SELECT id, codigo, material, categoria, unidade, quantidade, estoque_minimo, data_atualizacao
                FROM estoque
                WHERE quantidade <= estoque_minimo
                ORDER BY material ASC
                """
            )
        else:
            cursor.execute(
                """
                SELECT id, codigo, material, categoria, unidade, quantidade, estoque_minimo, data_atualizacao
                FROM estoque
                ORDER BY id DESC
                """
            )
        return [tuple(r) for r in cursor.fetchall()]

    def ajustar_quantidade_estoque(self, material_id, delta):
        cursor = self.conn.cursor()
        cursor.execute("SELECT quantidade FROM estoque WHERE id = ?", (material_id,))
        row = cursor.fetchone()
        if not row:
            return
        nova_qtd = max(0, int(row["quantidade"]) + int(delta))
        agora = datetime.now().strftime("%d/%m/%Y %H:%M")
        cursor.execute(
            "UPDATE estoque SET quantidade = ?, data_atualizacao = ? WHERE id = ?",
            (nova_qtd, agora, material_id),
        )
        self.conn.commit()

    def _garantir_fase3_tabelas(self):
        cur = self.conn.cursor()
        cur.execute("""
            CREATE TABLE IF NOT EXISTS tabela_precos (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                procedimento TEXT NOT NULL UNIQUE,
                descricao TEXT,
                preco REAL NOT NULL,
                moeda TEXT NOT NULL DEFAULT 'MT',
                ativo INTEGER NOT NULL DEFAULT 1
            )
        """)
        cur.execute("""
            CREATE TABLE IF NOT EXISTS pagamentos (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                paciente_id INTEGER NOT NULL,
                numero_recibo TEXT UNIQUE,
                data_hora TEXT NOT NULL,
                valor_pago REAL NOT NULL,
                metodo_pagamento TEXT NOT NULL,
                observacoes TEXT,
                recebido_por TEXT NOT NULL,
                FOREIGN KEY(paciente_id) REFERENCES pacientes(id) ON DELETE CASCADE
            )
        """)
        cur.execute("""
            CREATE TABLE IF NOT EXISTS config_clinica (
                id INTEGER PRIMARY KEY CHECK (id = 1),
                idioma TEXT NOT NULL DEFAULT 'pt',
                moeda TEXT NOT NULL DEFAULT 'MT'
            )
        """)
        cur.execute("INSERT OR IGNORE INTO config_clinica (id, idioma, moeda) VALUES (1, 'pt', 'MT')")
        cur.execute("SELECT COUNT(*) AS total FROM tabela_precos")
        if cur.fetchone()["total"] == 0:
            padroes = [
                ("Consulta de Avaliação", "Avaliação clínica e tratamento inicial", 50.0),
                ("Limpeza (Higienização)", "Limpeza odontológica profissional", 120.0),
                ("Radiografia", "Radiografia intra-oral", 80.0),
                ("Restauração", "Restauração composta (1 dente)", 350.0),
                ("Endodontia (Tratamento de Canal)", "Tratamento endodôntico", 900.0),
                ("Extração Simples", "Extração de dente simples", 250.0),
                ("Extração Cirúrgica", "Extração cirúrgica", 600.0),
                ("Ortopedia / Aparelho", "Procedimento ortodôntico", 1200.0),
                ("Implantes", "Instalação de implante (inclui cirurgia)", 2500.0),
                ("Protesio / Ponte", "Protese / ponte fixa", 1800.0),
            ]
            for proc, desc, preco in padroes:
                cur.execute(
                    "INSERT INTO tabela_precos (procedimento, descricao, preco, moeda, ativo) VALUES (?, ?, ?, 'MT', 1)",
                    (proc, desc, preco),
                )
        self.conn.commit()

    def obter_config(self) -> dict:
        cur = self.conn.cursor()
        cur.execute("SELECT * FROM config_clinica WHERE id = 1")
        row = cur.fetchone()
        if not row:
            return {"idioma": "pt", "moeda": "MT"}
        return {"idioma": row["idioma"], "moeda": row["moeda"]}

    def salvar_config(self, idioma: str, moeda: str) -> None:
        cur = self.conn.cursor()
        cur.execute(
            "UPDATE config_clinica SET idioma = ?, moeda = ? WHERE id = 1",
            (idioma or "pt", (moeda or "MT").strip().upper() or "MT"),
        )
        self.conn.commit()

    def obter_precos(self) -> list:
        cur = self.conn.cursor()
        cur.execute(
            "SELECT id, procedimento, descricao, preco, moeda, ativo FROM tabela_precos WHERE ativo = 1 ORDER BY procedimento ASC"
        )
        return [tuple(r) for r in cur.fetchall()]

    def salvar_preco_procedimento(self, procedimento: str, descricao: str, preco: float, moeda: str = "MT"):
        cur = self.conn.cursor()
        cur.execute(
            """
            INSERT INTO tabela_precos (procedimento, descricao, preco, moeda, ativo)
            VALUES (?, ?, ?, ?, 1)
            ON CONFLICT(procedimento) DO UPDATE SET
                descricao = excluded.descricao,
                preco = excluded.preco,
                moeda = excluded.moeda,
                ativo = 1
            """,
            (procedimento.strip(), (descricao or "").strip(), float(preco), (moeda or "MT").strip().upper() or "MT"),
        )
        self.conn.commit()

    def registrar_pagamento(self, paciente_id, valor_pago, metodo_pagamento, observacoes="", ator=None) -> str:
        cur = self.conn.cursor()
        cur.execute("SELECT id FROM pacientes WHERE id = ?", (paciente_id,))
        if not cur.fetchone():
            raise ValueError("Paciente não encontrado.")
        val = round(float(valor_pago), 2)
        if val <= 0:
            raise ValueError("O valor do pagamento deve ser maior que zero.")
        agora = datetime.now().strftime("%d/%m/%Y %H:%M")
        ano = datetime.now().strftime("%Y")
        cur.execute("SELECT COUNT(*) AS total FROM pagamentos")
        seq = int(cur.fetchone()["total"] or 0) + 1
        num_recibo = f"REC-{ano}-{seq:04d}"
        recebido_por = (ator.nome if ator else "Sistema")
        cur.execute(
            """
            INSERT INTO pagamentos (paciente_id, numero_recibo, data_hora, valor_pago, metodo_pagamento, observacoes, recebido_por)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (paciente_id, num_recibo, agora, val, (metodo_pagamento or "Numerário").strip(), (observacoes or "").strip(), recebido_por),
        )
        self.conn.commit()
        return num_recibo

    def obter_resumo_financeiro_paciente(self, paciente_id: int) -> dict:
        cur = self.conn.cursor()
        cur.execute("SELECT COALESCE(SUM(valor), 0.0) AS total FROM odontograma WHERE paciente_id = ?", (paciente_id,))
        orcado = round(float(cur.fetchone()["total"] or 0.0), 2)
        cur.execute("SELECT COALESCE(SUM(valor_pago), 0.0) AS total FROM pagamentos WHERE paciente_id = ?", (paciente_id,))
        pago = round(float(cur.fetchone()["total"] or 0.0), 2)
        return {"total_orcado": orcado, "total_pago": pago, "saldo_pendente": round(max(orcado - pago, 0.0), 2)}

    def listar_pagamentos_paciente(self, paciente_id: int):
        cur = self.conn.cursor()
        cur.execute(
            """
            SELECT id, data_hora, numero_recibo, valor_pago, metodo_pagamento, observacoes, recebido_por
            FROM pagamentos WHERE paciente_id = ? ORDER BY id DESC
            """,
            (paciente_id,),
        )
        return [tuple(r) for r in cur.fetchall()]

    def listar_todos_pagamentos(self):
        cur = self.conn.cursor()
        cur.execute(
            """
            SELECT id, data_hora, numero_recibo, valor_pago, metodo_pagamento, observacoes, recebido_por
            FROM pagamentos ORDER BY id DESC LIMIT 500
            """
        )
        return [tuple(r) for r in cur.fetchall()]


app = FastAPI(title="API Clínica Odontológica")
db_api = BancoDadosDental()
security_bearer = HTTPBearer(auto_error=False)


def get_current_user(credentials: Optional[HTTPAuthorizationCredentials] = Depends(security_bearer)) -> UserOut:
    if not credentials or credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Credenciais de autenticação ausentes.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    payload = decodificar_access_token(credentials.credentials)
    user_id = int(payload.get("sub", 0))
    user = db_api.obter_usuario_por_id(user_id)
    if not user or not user.ativo:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Usuário inativo ou não encontrado.",
        )
    return user


def require_role(*roles_permitidos: RoleEnum) -> Callable[[UserOut], UserOut]:
    def dependency(current_user: UserOut = Depends(get_current_user)) -> UserOut:
        if current_user.role not in roles_permitidos:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Permissão insuficiente para este perfil na clínica.",
            )
        return current_user
    return dependency


@app.post("/auth/login", response_model=TokenResponse)
def login(payload: LoginRequest):
    user = db_api.autenticar_usuario(str(payload.email), payload.password)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="E-mail ou senha inválidos.",
        )
    expires_seconds = ACCESS_TOKEN_EXPIRE_MINUTES * 60
    token = criar_access_token(user_id=user.id, email=str(user.email), role=user.role.value)
    return TokenResponse(
        access_token=token,
        token_type="bearer",
        expires_in=expires_seconds,
        user=user,
    )


@app.get("/auth/me", response_model=UserOut)
def me(current_user: UserOut = Depends(get_current_user)):
    return current_user


@app.delete("/users/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
def excluir_usuario(user_id: int, _: UserOut = Depends(require_role(RoleEnum.ADMIN))):
    db_api.excluir_usuario(user_id)

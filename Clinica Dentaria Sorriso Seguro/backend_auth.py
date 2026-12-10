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

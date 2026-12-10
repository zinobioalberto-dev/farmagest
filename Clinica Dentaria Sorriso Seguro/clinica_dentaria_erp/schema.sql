CREATE TABLE IF NOT EXISTS pacientes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nome_completo TEXT NOT NULL,
    data_nascimento TEXT,
    telefone TEXT NOT NULL,
    email TEXT,
    tipo_paciente TEXT DEFAULT 'Novo',
    referido_por TEXT,
    seguradora_convenio TEXT,
    numero_apolice TEXT,
    observacoes TEXT,
    criado_em TEXT DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS anamneses (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    paciente_id INTEGER NOT NULL,
    alergias TEXT,
    medicamentos TEXT,
    condicoes_medicas TEXT,
    queixa_principal TEXT,
    atualizado_em TEXT DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (paciente_id) REFERENCES pacientes(id)
);

CREATE TABLE IF NOT EXISTS profissionais (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nome TEXT NOT NULL,
    especialidade TEXT,
    cadeira_padrao TEXT,
    percentual_comissao REAL DEFAULT 0.0
);

CREATE TABLE IF NOT EXISTS agendamentos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    paciente_id INTEGER NOT NULL,
    profissional_id INTEGER,
    cadeira TEXT,
    data_hora TEXT NOT NULL,
    tipo_consulta TEXT NOT NULL,
    hora_preferida TEXT,
    status TEXT DEFAULT 'Agendado',
    notas TEXT,
    FOREIGN KEY (paciente_id) REFERENCES pacientes(id),
    FOREIGN KEY (profissional_id) REFERENCES profissionais(id)
);

CREATE TABLE IF NOT EXISTS odontograma_itens (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    paciente_id INTEGER NOT NULL,
    dente_fdi INTEGER NOT NULL,
    face TEXT NOT NULL,
    procedimento TEXT NOT NULL,
    status TEXT DEFAULT 'Planejado',
    valor_mzn REAL DEFAULT 0.0,
    atualizado_em TEXT DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (paciente_id) REFERENCES pacientes(id)
);

CREATE TABLE IF NOT EXISTS lancamentos_financeiros (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    paciente_id INTEGER,
    descricao TEXT NOT NULL,
    tipo TEXT NOT NULL,
    metodo_pagamento TEXT,
    valor_mzn REAL NOT NULL,
    status TEXT DEFAULT 'Pago',
    data_lancamento TEXT DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (paciente_id) REFERENCES pacientes(id)
);

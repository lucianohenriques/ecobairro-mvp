-- =============================================================================
-- EcoBairro — Schema SQLite 3 (Utilizado diretamente pela API Python)
-- Espelha integralmente as 5 tabelas da Atividade Prática 2 + Ecopontos (RF06/RF09)
-- =============================================================================

PRAGMA foreign_keys = ON;

-- 1. Tabela USUARIO
CREATE TABLE IF NOT EXISTS usuario (
    id_usuario INTEGER PRIMARY KEY AUTOINCREMENT,
    nome TEXT NOT NULL,
    cpf_cnpj TEXT NOT NULL UNIQUE,
    email TEXT NOT NULL UNIQUE,
    telefone TEXT NOT NULL,
    bairro TEXT NOT NULL,
    endereco TEXT NOT NULL,
    perfil TEXT NOT NULL DEFAULT 'MORADOR' CHECK (perfil IN ('MORADOR', 'COLETOR', 'GESTOR')),
    senha_hash TEXT NOT NULL,
    data_cadastro TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

-- 2. Tabela CATEGORIA_RESIDUO
CREATE TABLE IF NOT EXISTS categoria_residuo (
    id_categoria INTEGER PRIMARY KEY AUTOINCREMENT,
    nome_categoria TEXT NOT NULL UNIQUE,
    orientacao_descarte TEXT NOT NULL
);

-- 3. Tabela SOLICITACAO_COLETA
CREATE TABLE IF NOT EXISTS solicitacao_coleta (
    id_solicitacao INTEGER PRIMARY KEY AUTOINCREMENT,
    id_usuario INTEGER NOT NULL,
    id_categoria INTEGER NOT NULL,
    descricao_itens TEXT NOT NULL,
    quantidade_estimada TEXT NOT NULL,
    endereco_coleta TEXT NOT NULL,
    data_solicitacao TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    status TEXT NOT NULL DEFAULT 'PENDENTE' CHECK (status IN ('PENDENTE', 'AGENDADA', 'EM_ROTA', 'COLETADA', 'CANCELADA')),
    FOREIGN KEY (id_usuario) REFERENCES usuario(id_usuario),
    FOREIGN KEY (id_categoria) REFERENCES categoria_residuo(id_categoria)
);

-- 4. Tabela ATENDIMENTO_COLETA
CREATE TABLE IF NOT EXISTS atendimento_coleta (
    id_atendimento INTEGER PRIMARY KEY AUTOINCREMENT,
    id_solicitacao INTEGER NOT NULL UNIQUE,
    id_coletor INTEGER NOT NULL,
    data_agendada TEXT NOT NULL,
    data_conclusao TEXT NULL,
    peso_coletado_kg REAL NULL,
    observacao_coletor TEXT NULL,
    FOREIGN KEY (id_solicitacao) REFERENCES solicitacao_coleta(id_solicitacao),
    FOREIGN KEY (id_coletor) REFERENCES usuario(id_usuario)
);

-- 5. Tabela AVALIACAO
CREATE TABLE IF NOT EXISTS avaliacao (
    id_avaliacao INTEGER PRIMARY KEY AUTOINCREMENT,
    id_solicitacao INTEGER NOT NULL UNIQUE,
    nota INTEGER NOT NULL CHECK (nota BETWEEN 1 AND 5),
    comentario TEXT NULL,
    data_avaliacao TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    FOREIGN KEY (id_solicitacao) REFERENCES solicitacao_coleta(id_solicitacao)
);

-- 6. Tabela ECOPONTO (Suporte RF06 e RF09)
CREATE TABLE IF NOT EXISTS ecoponto (
    id_ecoponto INTEGER PRIMARY KEY AUTOINCREMENT,
    nome TEXT NOT NULL,
    bairro TEXT NOT NULL,
    endereco TEXT NOT NULL,
    materiais_aceitos TEXT NOT NULL,
    horario_funcionamento TEXT NOT NULL,
    ativo INTEGER NOT NULL DEFAULT 1 CHECK (ativo IN (0, 1))
);

-- Índices de otimização
CREATE INDEX IF NOT EXISTS idx_usuario_bairro ON usuario(bairro);
CREATE INDEX IF NOT EXISTS idx_solicitacao_status_data ON solicitacao_coleta(status, data_solicitacao);
CREATE INDEX IF NOT EXISTS idx_solicitacao_usuario ON solicitacao_coleta(id_usuario);
CREATE INDEX IF NOT EXISTS idx_ecoponto_bairro ON ecoponto(bairro);

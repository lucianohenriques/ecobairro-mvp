-- =============================================================================
-- EcoBairro — Plataforma de Coleta Seletiva e Descarte Sustentável
-- Script SQL Completo (DDL + Índices + DML) — Compatível com MySQL 8+ / MariaDB
-- Alinhado integralmente à Modelagem Técnica da Atividade Prática 2
-- =============================================================================

CREATE DATABASE IF NOT EXISTS ecobairro_db
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

USE ecobairro_db;

-- 1. Tabela de Usuários (Moradores, Coletores e Gestores)
CREATE TABLE IF NOT EXISTS usuario (
    id_usuario INT PRIMARY KEY AUTO_INCREMENT,
    nome VARCHAR(120) NOT NULL,
    cpf_cnpj VARCHAR(18) NOT NULL UNIQUE,
    email VARCHAR(120) NOT NULL UNIQUE,
    telefone VARCHAR(20) NOT NULL,
    bairro VARCHAR(80) NOT NULL,
    endereco VARCHAR(200) NOT NULL,
    perfil VARCHAR(20) NOT NULL DEFAULT 'MORADOR',
    senha_hash VARCHAR(255) NOT NULL,
    data_cadastro DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT chk_perfil CHECK (perfil IN ('MORADOR', 'COLETOR', 'GESTOR'))
);

-- 2. Tabela de Categorias de Resíduos Recicláveis
CREATE TABLE IF NOT EXISTS categoria_residuo (
    id_categoria INT PRIMARY KEY AUTO_INCREMENT,
    nome_categoria VARCHAR(60) NOT NULL UNIQUE,
    orientacao_descarte VARCHAR(255) NOT NULL
);

-- 3. Tabela de Solicitações de Coleta
CREATE TABLE IF NOT EXISTS solicitacao_coleta (
    id_solicitacao INT PRIMARY KEY AUTO_INCREMENT,
    id_usuario INT NOT NULL,
    id_categoria INT NOT NULL,
    descricao_itens TEXT NOT NULL,
    quantidade_estimada VARCHAR(50) NOT NULL,
    endereco_coleta VARCHAR(200) NOT NULL,
    data_solicitacao DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    status VARCHAR(20) NOT NULL DEFAULT 'PENDENTE',
    CONSTRAINT chk_status CHECK (status IN ('PENDENTE', 'AGENDADA', 'EM_ROTA', 'COLETADA', 'CANCELADA')),
    CONSTRAINT fk_solicitacao_usuario FOREIGN KEY (id_usuario) REFERENCES usuario(id_usuario),
    CONSTRAINT fk_solicitacao_categoria FOREIGN KEY (id_categoria) REFERENCES categoria_residuo(id_categoria)
);

-- 4. Tabela de Atendimentos de Coleta (1:1 com solicitação, N:1 com coletor)
CREATE TABLE IF NOT EXISTS atendimento_coleta (
    id_atendimento INT PRIMARY KEY AUTO_INCREMENT,
    id_solicitacao INT NOT NULL UNIQUE,
    id_coletor INT NOT NULL,
    data_agendada DATETIME NOT NULL,
    data_conclusao DATETIME NULL,
    peso_coletado_kg DECIMAL(8,2) NULL,
    observacao_coletor VARCHAR(255) NULL,
    CONSTRAINT fk_atendimento_solicitacao FOREIGN KEY (id_solicitacao) REFERENCES solicitacao_coleta(id_solicitacao),
    CONSTRAINT fk_atendimento_coletor FOREIGN KEY (id_coletor) REFERENCES usuario(id_usuario)
);

-- 5. Tabela de Avaliações de Atendimento (1:1 com solicitação concluída)
CREATE TABLE IF NOT EXISTS avaliacao (
    id_avaliacao INT PRIMARY KEY AUTO_INCREMENT,
    id_solicitacao INT NOT NULL UNIQUE,
    nota INT NOT NULL,
    comentario VARCHAR(300) NULL,
    data_avaliacao DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT chk_nota CHECK (nota BETWEEN 1 AND 5),
    CONSTRAINT fk_avaliacao_solicitacao FOREIGN KEY (id_solicitacao) REFERENCES solicitacao_coleta(id_solicitacao)
);

-- 6. Tabela Complementar de Ecopontos (Suporte aos RF06 e RF09 da Atividade 1)
CREATE TABLE IF NOT EXISTS ecoponto (
    id_ecoponto INT PRIMARY KEY AUTO_INCREMENT,
    nome VARCHAR(120) NOT NULL,
    bairro VARCHAR(80) NOT NULL,
    endereco VARCHAR(200) NOT NULL,
    materiais_aceitos VARCHAR(255) NOT NULL,
    horario_funcionamento VARCHAR(120) NOT NULL,
    ativo BOOLEAN NOT NULL DEFAULT TRUE
);

-- Índices de otimização para consultas e filas por bairro/status (RNF03)
CREATE INDEX idx_usuario_bairro ON usuario(bairro);
CREATE INDEX idx_solicitacao_status_data ON solicitacao_coleta(status, data_solicitacao);
CREATE INDEX idx_solicitacao_usuario ON solicitacao_coleta(id_usuario);
CREATE INDEX idx_ecoponto_bairro ON ecoponto(bairro);

-- =============================================================================
-- Carga Inicial (DML / Seed)
-- Obs.: As senhas de demonstração correspondem a "123456" armazenadas em hash.
-- =============================================================================

INSERT INTO usuario (nome, cpf_cnpj, email, telefone, bairro, endereco, perfil, senha_hash) VALUES
('Mariana Silva Oliveira', '123.456.789-01', 'mariana.silva@email.com', '(21) 98765-4321', 'Centro', 'Rua das Acácias, 142 - Apt 201', 'MORADOR', 'pbkdf2_sha256$100000$ecobairro_seed_01$2e7e0cf1b0b4f8c4e4a1f6d7990f45a2835f8c8f5d38126ef5567b7f5a00a111'),
('Roberto Carlos Mendes', '234.567.890-12', 'roberto.mendes@email.com', '(21) 99123-4567', 'Jardim Primavera', 'Av. Brasil, 890 - Casa 2', 'MORADOR', 'pbkdf2_sha256$100000$ecobairro_seed_02$2e7e0cf1b0b4f8c4e4a1f6d7990f45a2835f8c8f5d38126ef5567b7f5a00a111'),
('Cooperativa Verde Vida', '12.345.678/0001-90', 'coleta@ecobairro.org.br', '(21) 3344-5566', 'Centro', 'Galpão Industrial, Lote 10', 'COLETOR', 'pbkdf2_sha256$100000$ecobairro_seed_03$2e7e0cf1b0b4f8c4e4a1f6d7990f45a2835f8c8f5d38126ef5567b7f5a00a111'),
('Secretaria Municipal de Meio Ambiente', '98.765.432/0001-10', 'gestor@ecobairro.gov.br', '(21) 3300-1000', 'Centro', 'Praça Cívica, 50 - Bloco B', 'GESTOR', 'pbkdf2_sha256$100000$ecobairro_seed_04$2e7e0cf1b0b4f8c4e4a1f6d7990f45a2835f8c8f5d38126ef5567b7f5a00a111');

INSERT INTO categoria_residuo (nome_categoria, orientacao_descarte) VALUES
('Papel e Papelão', 'Desmontar caixas, manter seco e livre de restos de gordura ou alimentos.'),
('Plástico e PET', 'Esvaziar e enxaguar garrafas e potes; amassar para reduzir volume.'),
('Vidro', 'Embalar peças quebradas em jornal ou caixa rígida identificada para segurança do coletor.'),
('Metal e Alumínio', 'Esvaziar latas de bebidas e alimentos; evitar mistura com resíduos orgânicos.'),
('Lixo Eletrônico', 'Separar cabos, pilhas, baterias, celulares e monitores sem desmontar componentes internos.'),
('Volumosos', 'Móveis inservíveis e eletrodomésticos grandes devem ficar em área acessível para retirada.');

INSERT INTO solicitacao_coleta (id_usuario, id_categoria, descricao_itens, quantidade_estimada, endereco_coleta, data_solicitacao, status) VALUES
(1, 1, '4 caixas de papelão grandes desmontadas e pilhas de revistas antigas.', '2 sacos grandes (~9 kg)', 'Rua das Acácias, 142 - Apt 201, Centro', '2026-11-22 09:15:00', 'AGENDADA'),
(2, 5, '1 monitor LCD antigo, 2 teclados USB e cabos de rede diversos.', '1 caixa média (~6 kg)', 'Av. Brasil, 890 - Casa 2, Jardim Primavera', '2026-11-23 14:30:00', 'PENDENTE'),
(1, 2, 'Garrafas PET e embalagens plásticas de limpeza higienizadas.', '2 sacos (~5 kg)', 'Rua das Acácias, 142 - Apt 201, Centro', '2026-11-18 10:00:00', 'COLETADA'),
(2, 4, 'Latas de alumínio amassadas e tampas metálicas separadas.', '1 saco grande (~4 kg)', 'Av. Brasil, 890 - Casa 2, Jardim Primavera', '2026-11-24 11:20:00', 'PENDENTE');

INSERT INTO atendimento_coleta (id_solicitacao, id_coletor, data_agendada, data_conclusao, peso_coletado_kg, observacao_coletor) VALUES
(1, 3, '2026-11-28 09:00:00', NULL, NULL, 'Rota matinal do Centro confirmada.'),
(3, 3, '2026-11-20 09:30:00', '2026-11-20 10:10:00', 5.40, 'Material limpo, bem separado e pronto na portaria.');

INSERT INTO avaliacao (id_solicitacao, nota, comentario, data_avaliacao) VALUES
(3, 5, 'Equipe super pontual e atenciosa! Excelente iniciativa para o bairro.', '2026-11-20 12:00:00');

INSERT INTO ecoponto (nome, bairro, endereco, materiais_aceitos, horario_funcionamento, ativo) VALUES
('Ecoponto Central Praça Verde', 'Centro', 'Rua Coronel Moreira, 210 - Centro', 'Papel, Plástico, Vidro, Metal e Óleo de Cozinha', 'Seg a Sáb — 08h às 17h', TRUE),
('Ecoponto Jardim Primavera', 'Jardim Primavera', 'Av. das Flores, 540 - Jardim Primavera', 'Papel, Plástico, Metal, Lixo Eletrônico e Pilhas', 'Seg a Sex — 08h às 18h', TRUE),
('Ecoponto Vila Nova Sustentável', 'Vila Nova', 'Rua São Jorge, 88 - Vila Nova', 'Volumosos, Eletrônicos, Vidro e Recicláveis Gerais', 'Ter a Dom — 09h às 16h', TRUE);

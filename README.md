# EcoBairro — Plataforma de Coleta Seletiva e Descarte Sustentável (v1.0 Final)

**Disciplina:** Projetos e Práticas de Extensão II — Análise e Desenvolvimento de Sistemas  
**Etapas Concluídas:** Atividade Prática 3 (MVP Funcional) & Atividade Final / Unidade IV (Versão 1.0 Final)  
**Autor:** Luciano Henriques  

### Documentos Finais (Entrega Unidade IV)
- **Documento Técnico Final:** [PDF](docs/DOCUMENTO_TECNICO_FINAL.pdf) | [Markdown](docs/DOCUMENTO_TECNICO_FINAL.md)
- **Documento de Extensão e Validação (12/12 Testes):** [PDF](docs/DOCUMENTO_EXTENSAO_FINAL.pdf) | [Markdown](docs/DOCUMENTO_EXTENSAO_FINAL.md)
- **Apresentação Final (Slides PowerPoint):** [APRESENTACAO_FINAL_ECOBAIRRO.pptx](docs/APRESENTACAO_FINAL_ECOBAIRRO.pptx)
- **Documentação da Atividade 3 (MVP):** [PDF](docs/DOCUMENTACAO_ATIVIDADE_3.pdf) | [Markdown](docs/DOCUMENTACAO_ATIVIDADE_3.md)

---

## 1. Descrição do Projeto

### 1.1 Nome do Sistema
**EcoBairro — Plataforma de Coleta Seletiva e Descarte Sustentável**

### 1.2 Objetivo
Desenvolver a primeira versão funcional (MVP — *Minimum Viable Product*) de uma plataforma web responsiva que permita aos moradores agendar coletas seletivas domiciliares em menos de 2 minutos, localizar pontos de entrega voluntária (ecopontos), acompanhar o andamento dos chamados em tempo real e avaliar os atendimentos, conectando cidadãos, cooperativas de reciclagem e gestores públicos municipais.

### 1.3 Problema Resolvido
Moradores de bairros urbanos enfrentam dificuldade para descartar corretamente materiais recicláveis em grande volume, resíduos eletrônicos e volumosos por falta de informações claras sobre dias de passagem da coleta e ausência de um canal digital de solicitação. Isso gera descarte irregular em vias públicas, perda de matéria-prima limpa pelas cooperativas e altos custos de limpeza urbana ao poder público.

### 1.4 Público-Alvo
- **Moradores e Cidadãos (`MORADOR`):** consultam ecopontos, solicitam coletas seletivas, acompanham o status e avaliam os atendimentos concluídos.
- **Cooperativas de Reciclagem e Coletores (`COLETOR`):** visualizam a fila de solicitações pendentes por bairro em ordem FIFO, organizam rotas, agendam retiradas e registram o peso coletado.
- **Gestores Públicos e Secretarias de Meio Ambiente (`GESTOR`):** cadastram/gerenciam ecopontos, monitoram indicadores consolidados por bairro/categoria e exportam relatórios gerenciais em CSV.

---

## 2. Tecnologias Utilizadas

| Tecnologia | Finalidade |
| :--- | :--- |
| **HTML5** | Estrutura semântica das telas, formulários, tabelas e modais acessíveis |
| **CSS3** | Estilização responsiva (*mobile-first*) com a paleta institucional da Atividade 1 (`#0f5132` e `#15803d`) |
| **JavaScript (ES6+)** | Controle de interface, validações de formulário, consumo da API REST (`fetch`) e exportação CSV |
| **Python 3 (`http.server`, `hashlib`)** | Back-end HTTP + API REST sem dependências externas, autenticação via token Bearer e hash PBKDF2-SHA256 |
| **SQLite 3 (`sqlite3`)** | Banco de dados relacional real (`database/ecobairro.db`) executando `INSERT`, `SELECT`, `UPDATE` e `DELETE` |
| **SQL (MySQL / SQLite)** | Scripts DDL/DML completos com chaves estrangeiras, restrições `CHECK`, `UNIQUE` e índices |
| **Git & GitHub** | Controle de versão, histórico incremental de commits e hospedagem do repositório |

---

## 3. Arquitetura e Estrutura do Sistema

### 3.1 Arquitetura em Camadas (Unidade III)

```text
┌─────────────────────┐
│       Usuário       │  (Morador, Coletor ou Gestor via Navegador)
└──────────┬──────────┘
           ▼
┌─────────────────────┐
│    Interface Web    │  index.html + css/style.css + js/app.js + js/api.js
└──────────┬──────────┘
           ▼  HTTP / JSON (REST API + Bearer Token)
┌─────────────────────┐
│  API REST (Python)  │  server.py + backend/db.py (Regras RN01–RN08 & Algoritmos 1–4)
└──────────┬──────────┘
           ▼  SQL parametrizado (PRAGMA foreign_keys = ON)
┌─────────────────────┐
│  Banco de Dados SQL │  database/ecobairro.db (SQLite 3 — 6 tabelas relacionais)
└─────────────────────┘
```

### 3.2 Organização de Pastas e Arquivos

```text
ecobairro-mvp/
├── index.html                        # Interface SPA responsiva com 7 visões e 3 modais
├── server.py                         # Servidor web estático + API REST completa (Python 3)
├── README.md                         # Documentação técnica do repositório
├── .gitignore                        # Regras de arquivos ignorados no Git
├── backend/
│   ├── __init__.py                   # Inicialização do pacote backend
│   └── db.py                         # Conexão SQLite, PBKDF2-SHA256, carga inicial e inspeção SQL
├── css/
│   └── style.css                     # Folha de estilos com paleta oficial EcoBairro
├── js/
│   ├── api.js                        # Cliente HTTP (fetch) com autenticação Bearer
│   └── app.js                        # Controlador das telas, filtros em tempo real e exportação CSV
├── database/
│   ├── ecobairro.sql                 # Script SQL DDL + DML para MySQL 8+ / MariaDB
│   ├── ecobairro_sqlite.sql          # Script SQL DDL + índices utilizado pelo SQLite 3
│   └── verificar_banco.py            # Utilitário CLI para exibir todas as tabelas SQLite
├── tests/
│   └── test_mvp.py                   # Testes automatizados de integração da API, regras e banco
└── docs/
    ├── DOCUMENTACAO_ATIVIDADE_3.md   # Documento técnico completo para entrega acadêmica
    └── DOCUMENTACAO_ATIVIDADE_3.html # Versão diagramada pronta para exportar em PDF
```

### 3.3 Principais Endpoints da API REST

| Método | Rota | Descrição |
| :--- | :--- | :--- |
| `POST` | `/api/auth/register` | Cadastro de usuário (Algoritmo 1, RN01, RN02, hash PBKDF2) |
| `POST` | `/api/auth/login` | Autenticação por e-mail e senha (RN03) |
| `POST` | `/api/auth/logout` | Encerramento da sessão autenticada |
| `GET` | `/api/categorias` | Listagem das categorias de resíduos com orientação de descarte |
| `GET` | `/api/solicitacoes` | Consulta filtrada por busca/bairro/categoria/status e modo **Fila FIFO** |
| `POST` | `/api/solicitacoes` | Abertura de solicitação de coleta com protocolo `#` (Algoritmo 2) |
| `PATCH` | `/api/solicitacoes/:id/agendar` | Agendamento pela cooperativa (`PENDENTE` → `AGENDADA` + `atendimento_coleta`) |
| `PATCH` | `/api/solicitacoes/:id/em-rota` | Atualização de status (`AGENDADA` → `EM_ROTA`) |
| `PATCH` | `/api/solicitacoes/:id/concluir` | Conclusão da coleta com peso real > 0 (`COLETADA`, RN07) |
| `PATCH` | `/api/solicitacoes/:id/cancelar` | Cancelamento respeitando perfil e estado (RN05 / RN06) |
| `POST` | `/api/solicitacoes/:id/avaliar` | Avaliação 1 a 5 estrelas pelo morador solicitante (RN08) |
| `GET / POST / PATCH / DELETE` | `/api/ecopontos` | Consulta pública (RF06) e CRUD completo pelo perfil `GESTOR` (RF09) |
| `GET` | `/api/relatorios` | Indicadores gerenciais por bairro e categoria (RF10 / HU05) |
| `GET / POST` | `/api/db/inspecao` e `/api/db/reset` | Inspeção em tempo real das 6 tabelas SQLite e restauração do seed |

---

## 4. Regras de Negócio Implementadas

| Código | Regra de Negócio | Onde é Validada |
| :--- | :--- | :--- |
| **RN01** | Não permitir cadastro de usuários com e-mail ou CPF/CNPJ duplicado | API (`server.py`) + `UNIQUE` no SQLite/MySQL |
| **RN02** | Não permitir campos obrigatórios vazios, e-mail malformado, CPF/CNPJ inválido (≠ 11/14 dígitos) ou senha com menos de 6 caracteres | Front-End (`app.js`) + API (`server.py`) + `NOT NULL` |
| **RN03** | Validar acesso por e-mail e senha comparando com hash criptográfico PBKDF2-SHA256 (RNF01) | API (`server.py` + `backend/db.py`) |
| **RN04** | Permitir acesso às rotas e telas internas apenas para usuários autenticados (exceto consulta pública de Ecopontos — RF06) | Front-End (`navegarPara`) + API (`_exigir_autenticacao`) |
| **RN05** | Garantir transições válidas do ciclo de vida da solicitação (`PENDENTE` → `AGENDADA` → `EM_ROTA` → `COLETADA` ou `CANCELADA`) | API (`server.py`) + `CHECK` no banco |
| **RN06** | Restringir operações por perfil: apenas `COLETOR`/`GESTOR` agendam, iniciam rota ou concluem; apenas `GESTOR` cria/altera/exclui ecopontos; `MORADOR` vê e cancela apenas suas solicitações pendentes | API (`server.py`) + UI adaptativa (`app.js`) |
| **RN07** | Não permitir conclusão de coleta com peso zerado ou negativo (`peso_coletado_kg > 0`) | Modal HTML + API (`server.py`) |
| **RN08** | Permitir avaliação (nota inteira de 1 a 5) apenas uma única vez por solicitação, exclusivamente após status `COLETADA` e pelo morador solicitante | API (`server.py`) + `UNIQUE`/`CHECK` em `avaliacao` |

---

## 5. Alinhamento com as Atividades 1 e 2

- **Banco de Dados (Atividade 2):** implementadas fielmente todas as **5 tabelas modeladas** (`usuario`, `categoria_residuo`, `solicitacao_coleta`, `atendimento_coleta`, `avaliacao`) com os exatos atributos, chaves primárias/estrangeiras e restrições, acrescidas da tabela `ecoponto` para suportar os requisitos RF06 e RF09 da Atividade 1.
- **Algoritmos (Atividade 2):**
  1. `CadastrarUsuario` → `POST /api/auth/register`
  2. `RegistrarSolicitacaoColeta` → `POST /api/solicitacoes`
  3. `ProcessarFilaColetasPorBairro` (Fila **FIFO**) → `GET /api/solicitacoes?modo=fila` + `/agendar` + `/concluir`
  4. `ConsultarHistoricoSolicitacoes` → `GET /api/solicitacoes` com filtros dinâmicos.

---

## 6. Instruções de Execução

### 6.1 Pré-requisitos
- **Python 3.10 ou superior** instalado (já inclui `sqlite3` nativamente — **nenhum pacote externo é necessário**).
- Navegador web atualizado (Chrome, Edge, Firefox ou Safari).
- **Git** instalado (para clonar o repositório).

### 6.2 Passos para Execução

```bash
# 1. Clonar o repositório
git clone https://github.com/lucianohenriques/ecobairro-mvp.git
cd ecobairro-mvp

# 2. Iniciar o servidor web + API REST + banco SQLite (criado automaticamente)
python server.py
```

Após iniciar, abra no navegador:
- **`http://127.0.0.1:8000`**

### 6.3 Configuração do Banco de Dados
- **Nome do banco (SQLite — padrão automático):** `database/ecobairro.db`
- **Scripts SQL utilizados:**
  - SQLite 3: `database/ecobairro_sqlite.sql` (executado automaticamente na primeira inicialização de `server.py`)
  - MySQL 8+ / MariaDB: `database/ecobairro.sql` (caso queira importar no MySQL Workbench / phpMyAdmin — banco `ecobairro_db`)
- **Usuário e permissões (SQLite):** não requer usuário/senha de SGBD externo; apenas permissão de leitura e escrita na pasta `database/`. Em MySQL, utilize um usuário com privilégios `CREATE, SELECT, INSERT, UPDATE, DELETE` sobre o schema `ecobairro_db`.
- **Reinicializar ou inspecionar o banco via terminal:**

```bash
# Inspecionar todas as 6 tabelas no terminal
python database/verificar_banco.py

# Restaurar o banco para os dados iniciais (seed)
python server.py --reset-db
```

### 6.4 Contas de Demonstração Pré-Cadastradas (Senha: `123456`)

| Perfil | E-mail | Senha |
| :--- | :--- | :--- |
| **Morador (Centro)** | `mariana.silva@email.com` | `123456` |
| **Morador (Jardim Primavera)** | `roberto.mendes@email.com` | `123456` |
| **Coletor / Cooperativa** | `coleta@ecobairro.org.br` | `123456` |
| **Gestor Ambiental** | `gestor@ecobairro.gov.br` | `123456` |

---

## 7. Testes Automatizados

Para validar automaticamente todas as regras de negócio (`RN01`–`RN08`), ordenação FIFO e operações `INSERT`/`SELECT`/`UPDATE`/`DELETE` no banco SQLite:

```bash
python -m unittest tests/test_mvp.py -v
```

---

## 8. Evidências do Sistema em Execução

### Tela de Acesso e Cadastro
![Login e Cadastro](docs/evidencias/01-login-cadastro.png)

### Painel Geral (KPIs e Notificações RF07)
![Painel Geral](docs/evidencias/02-painel-dashboard.png)

### Fila de Atendimento FIFO por Bairro (Algoritmo 3)
![Fila FIFO](docs/evidencias/03-fila-fifo-coletas.png)

### Relatórios Gerenciais v1.0 (Gráficos + Exportação CSV)
![Relatórios Gerenciais](docs/evidencias/04-relatorios-gerenciais.png)

### Consulta e Gestão de Ecopontos (RF06 / RF09)
![Ecopontos](docs/evidencias/08-ecopontos-gestao.png)

### Validação Automatizada (12/12 Casos de Teste Aprovados)
![Testes Automatizados](docs/evidencias/07-testes-automatizados.png)

### Verificação do Banco de Dados SQLite (6 Tabelas Populadas)
![Banco SQLite Completo](docs/evidencias/05-banco-sql-completo.png)

### Histórico de Commits no GitHub
![Histórico de Commits](docs/evidencias/06-github-commits.png)

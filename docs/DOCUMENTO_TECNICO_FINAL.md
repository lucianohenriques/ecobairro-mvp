# Documento Técnico Final — Projeto EcoBairro (v1.0)

**Curso:** Análise e Desenvolvimento de Sistemas  
**Disciplina:** Projetos e Práticas de Extensão II (PPEII) — Unidade IV (Atividade Final)  
**Sistema:** EcoBairro — Plataforma de Coleta Seletiva e Descarte Sustentável  
**Autor:** Luciano Henriques  
**Repositório GitHub:** https://github.com/lucianohenriques/ecobairro-mvp  

---

## 2.1 Arquitetura da Solução

O sistema **EcoBairro v1.0** adota uma **arquitetura cliente-servidor em 3 camadas lógicas** (Apresentação, Aplicação/API REST e Persistência Relacional), promovendo baixo acoplamento, facilidade de manutenção e execução portátil sem dependência de bibliotecas externas.

```text
┌─────────────────────────────────────────────────────────────────────────┐
│                         CAMADA DE APRESENTAÇÃO                          │
│   Navegador Web (Desktop / Mobile) — HTML5 + CSS3 + JavaScript (ES6+)   │
│   index.html | css/style.css | js/api.js (fetch + Bearer) | js/app.js   │
└────────────────────────────────────┬────────────────────────────────────┘
                                     │ Requisições HTTP/JSON (REST API)
                                     ▼
┌─────────────────────────────────────────────────────────────────────────┐
│                        CAMADA DE APLICAÇÃO / API                        │
│       Servidor HTTP & API REST em Python 3 (ThreadingHTTPServer)        │
│   server.py (Roteamento, Autenticação Bearer, Regras RN01–RN08, FIFO)   │
│   backend/db.py (PBKDF2-HMAC-SHA256, Context Manager SQLite, Seed)      │
└────────────────────────────────────┬────────────────────────────────────┘
                                     │ SQL Parametrizado (PRAGMA foreign_keys = ON)
                                     ▼
┌─────────────────────────────────────────────────────────────────────────┐
│                          CAMADA DE PERSISTÊNCIA                         │
│        Banco de Dados Relacional SQLite 3 (database/ecobairro.db)       │
│   6 Tabelas Normalizadas (3FN) + Script equivalente MySQL (ecobairro.sql)│
└─────────────────────────────────────────────────────────────────────────┘
```

### Fluxo Completo de Dados
1. **Envio de Dados:** O usuário interage com os formulários e filtros em `index.html`. O controlador `js/app.js` valida campos básicos de usabilidade e aciona o cliente HTTP `js/api.js`, que serializa o objeto em **JSON** e envia via `fetch` com o cabeçalho `Authorization: Bearer <token>` nas rotas autenticadas.
2. **Processamento e Regras de Negócio:** O servidor `server.py` recebe a requisição, valida o token de sessão (`RN04`), verifica permissões por perfil (`RN06`), aplica as validações de domínio (`RN01`, `RN02`, `RN03`, `RN05`, `RN07`, `RN08`), gera/valida hashes de senha via **PBKDF2-HMAC-SHA256** (100.000 iterações + *salt* aleatório) e executa a lógica dos algoritmos (como ordenação **FIFO** da fila por bairro).
3. **Armazenamento Relacional:** A camada `backend/db.py` abre conexões gerenciadas por `@contextmanager` com `PRAGMA foreign_keys = ON` e executa instruções SQL parametrizadas (`INSERT`, `SELECT`, `UPDATE`, `DELETE`) contra `database/ecobairro.db`, garantindo integridade referencial, atomicidade (`commit`/`rollback`) e fechamento determinístico da conexão.

---

## 2.2 Tecnologias Utilizadas

| Tecnologia | Versão / Padrão | Finalidade no Projeto |
| :--- | :--- | :--- |
| **HTML5** | Semântico | Estrutura das 7 visões da aplicação SPA, formulários, tabelas e 3 modais acessíveis |
| **CSS3** | Grid / Flexbox | Layout responsivo (*mobile-first*), gráficos de barras horizontais e paleta oficial (`#0f5132` / `#15803d`) |
| **JavaScript** | ES6+ | Manipulação do DOM, consumo assíncrono da API (`fetch`), filtros em tempo real e exportação CSV |
| **Python** | 3.14 (stdlib) | Back-end HTTP (`http.server`), API REST JSON, gestão de sessões e criptografia `hashlib.pbkdf2_hmac` |
| **SQLite** | 3.50 (`sqlite3`) | Banco de dados relacional embutido (`database/ecobairro.db`) com persistência real em disco |
| **SQL (MySQL / SQLite)** | ANSI / MySQL 8+ | Scripts DDL/DML (`ecobairro.sql` e `ecobairro_sqlite.sql`) com PK, FK, `UNIQUE`, `CHECK` e índices |
| **unittest (Python)** | stdlib | Suíte automatizada de validação com 12 casos de teste ponta a ponta (`tests/test_mvp.py`) |
| **Git & GitHub** | Git 2.56 | Controle de versão distribuído, histórico incremental de commits e publicação do repositório |

---

## 2.3 Estrutura do Banco de Dados

O banco de dados `ecobairro_db` / `ecobairro.db` foi normalizado até a **3ª Forma Normal (3FN)** e mantém fidelidade integral às **5 entidades modeladas na Atividade Prática 2**, acrescidas da entidade complementar `ecoponto` para atender diretamente aos requisitos **RF06** e **RF09** da Atividade Prática 1.

### Diagrama Entidade-Relacionamento (DER Final)

```text
┌───────────────────┐ 1        N ┌──────────────────────┐ N        1 ┌─────────────────────┐
│      USUARIO      ├────────────┤  SOLICITACAO_COLETA  ├────────────┤  CATEGORIA_RESIDUO  │
│ PK id_usuario     │  solicita  │ PK id_solicitacao    │ classifica │ PK id_categoria     │
│ UK cpf_cnpj       │            │ FK id_usuario        │            │ UK nome_categoria   │
│ UK email          │            │ FK id_categoria      │            │    orientacao_desc. │
│    nome, bairro   │            │    descricao_itens   │            └─────────────────────┘
│    perfil (CHK)   │            │    quantidade_est.   │
│    senha_hash     │            │    endereco_coleta   │
└─────────┬─────────┘            │    data_solicitacao  │
          │ 1                    │    status (CHK)      │
          │ atende               └───────┬──────┬───────┘
          │ N                          1 │      │ 1
┌─────────▼─────────┐                    │      │
│ATENDIMENTO_COLETA │◄───────────────────┘      │
│ PK id_atendimento │ 1   gera atendimento      │ 1 avalia
│ FK id_solicitacao │ (UNIQUE)                  ▼
│ FK id_coletor     │            ┌──────────────────────┐        ┌─────────────────────┐
│    data_agendada  │            │      AVALIACAO       │        │      ECOPONTO       │
│    data_conclusao │            │ PK id_avaliacao      │        │ PK id_ecoponto      │
│    peso_coletado  │            │ FK id_solicitacao UK │        │    nome, bairro     │
│    obs_coletor    │            │    nota (1..5 CHK)   │        │    endereco         │
└───────────────────┘            │    comentario        │        │    materiais_aceitos│
                                 │    data_avaliacao    │        │    horario, ativo   │
                                 └──────────────────────┘        └─────────────────────┘
```

### Modelo Relacional e Atendimento aos Requisitos

| Tabela | Chave Primária | Chaves Estrangeiras / Restrições | Papel Funcional e Requisitos Atendidos |
| :--- | :--- | :--- | :--- |
| **`usuario`** | `id_usuario` | `UNIQUE(cpf_cnpj)`, `UNIQUE(email)`, `CHECK(perfil IN ('MORADOR','COLETOR','GESTOR'))` | Armazena moradores, coletores e gestores com hash PBKDF2 (RF01, RF02, RNF01) |
| **`categoria_residuo`** | `id_categoria` | `UNIQUE(nome_categoria)` | Classifica materiais recicláveis e fornece orientação de descarte no formulário (RF03) |
| **`solicitacao_coleta`** | `id_solicitacao` | `FK(id_usuario)`, `FK(id_categoria)`, `CHECK(status IN ('PENDENTE','AGENDADA','EM_ROTA','COLETADA','CANCELADA'))` | Registra protocolos de coleta e controla o ciclo de vida dos pedidos (RF03, RF04, RF05, RF08) |
| **`atendimento_coleta`** | `id_atendimento` | `FK UNIQUE(id_solicitacao)`, `FK(id_coletor)` | Vincula 1:1 o agendamento, coletor responsável, data de conclusão e peso aferido em kg (RF05, RF10) |
| **`avaliacao`** | `id_avaliacao` | `FK UNIQUE(id_solicitacao)`, `CHECK(nota BETWEEN 1 AND 5)` | Armazena satisfação única (1 a 5 estrelas) e comentário após coleta concluída (RN08) |
| **`ecoponto`** | `id_ecoponto` | `CHECK(ativo IN (0, 1))` | Mantém pontos fixos de entrega voluntária para consulta pública e gestão (RF06, RF09) |

**Índices de desempenho (RNF03):** `idx_usuario_bairro`, `idx_solicitacao_status_data`, `idx_solicitacao_usuario` e `idx_ecoponto_bairro`, otimizando filtros da fila FIFO e relatórios consolidados (`GROUP BY`).

---

## 2.4 Principais Algoritmos Implementados

### Algoritmo 1 — Cadastro e Validação de Usuário (`POST /api/auth/register`)
- **Objetivo:** Cadastrar novos moradores, coletores ou gestores garantindo integridade cadastral, unicidade e segurança de credenciais.
- **Entrada de dados:** `nome`, `cpf_cnpj`, `email`, `telefone`, `bairro`, `endereco`, `perfil` e `senha`.
- **Processamento:**
  1. Validar ausência de campos vazios (`RN02`), formato de e-mail por expressão regular, tamanho de CPF/CNPJ (11 ou 14 dígitos) e senha mínima de 6 caracteres.
  2. Consultar a tabela `usuario` verificando unicidade de `email` e `cpf_cnpj` (`RN01`).
  3. Gerar `senha_hash` com `PBKDF2-HMAC-SHA256` + *salt* aleatório de 16 bytes (RNF01).
  4. Executar `INSERT INTO usuario` e emitir token de sessão `Bearer`.
- **Resultado esperado:** Usuário persistido no SQLite (HTTP `201`) com sessão ativa, ou erro específico (`400`/`409`) detalhando a regra violada.

### Algoritmo 2 — Registro de Solicitação de Coleta (`POST /api/solicitacoes`)
- **Objetivo:** Permitir que usuários autenticados abram pedidos de coleta seletiva com geração automática de protocolo.
- **Entrada de dados:** `token` (sessão), `id_categoria`, `descricao_itens`, `quantidade_estimada` e `endereco_coleta`.
- **Processamento:**
  1. Verificar autenticação ativa pelo token (`RN04`).
  2. Validar preenchimento obrigatório dos campos (`RN02`) e existência da categoria na tabela `categoria_residuo`.
  3. Atribuir status inicial `'PENDENTE'` (`RN05`) e carimbo temporal atual (`data_solicitacao`).
  4. Executar `INSERT INTO solicitacao_coleta` e retornar o protocolo gerado (`id_solicitacao`).
- **Resultado esperado:** Novo protocolo gravado no banco (HTTP `201`) e disponibilizado imediatamente na fila de atendimento do bairro.

### Algoritmo 3 — Processamento da Fila de Coletas por Bairro — FIFO (`GET /api/solicitacoes?modo=fila`, `/agendar`, `/em-rota`, `/concluir`)
- **Objetivo:** Garantir atendimento justo por ordem de chegada (*First In, First Out*) para as equipes de coleta, registrando o ciclo completo em `atendimento_coleta`.
- **Entrada de dados:** `token` (perfil `COLETOR`/`GESTOR`), filtros (`bairro`, `categoria`, `status`), ação (`AGENDAR`, `EM_ROTA`, `CONCLUIR`), `data_agendada`, `peso_coletado_kg` e `observacao_coletor`.
- **Processamento:**
  1. Verificar perfil autorizado (`RN06`).
  2. Consultar solicitações ativas ordenadas crescentemente por `data_solicitacao ASC, id_solicitacao ASC` (Fila FIFO).
  3. Validar transição permitida pela máquina de estados (`RN05`): `PENDENTE → AGENDADA → EM_ROTA → COLETADA`.
  4. Ao **Agendar**, atualizar `solicitacao_coleta.status = 'AGENDADA'` e inserir registro em `atendimento_coleta`.
  5. Ao **Concluir**, validar `peso_coletado_kg > 0` (`RN07`), atualizar `status = 'COLETADA'` e gravar `data_conclusao` e peso real em `atendimento_coleta`.
- **Resultado esperado:** Status e atendimento atualizados atomicamente no SQLite e refletidos nas notificações do painel do morador (RF07).

### Algoritmo 4 — Consulta Filtrada e Relatórios Gerenciais (`GET /api/solicitacoes` e `GET /api/relatorios`)
- **Objetivo:** Exibir histórico filtrado em tempo real para moradores/operadores e consolidar indicadores ambientais para gestores públicos.
- **Entrada de dados:** `token`, `busca`, `bairro`, `categoria`, `status` e `modo`.
- **Processamento:**
  1. Aplicar escopo de privacidade por perfil (`MORADOR` filtra `WHERE s.id_usuario = ?`; `COLETOR`/`GESTOR` consultam toda a base).
  2. Executar `JOIN` relacional entre `solicitacao_coleta`, `usuario`, `categoria_residuo`, `atendimento_coleta` e `avaliacao` aplicando os filtros ativos.
  3. Nos relatórios gerenciais, executar agregações SQL (`COUNT`, `SUM`, `AVG`, `GROUP BY bairro`, `GROUP BY categoria`) para gerar KPIs, gráficos de barras horizontais e exportação em CSV (RF10).
- **Resultado esperado:** Listagem filtrada em menos de 2 segundos (RNF03) e relatórios prontos para apoio à tomada de decisão pública.

---

## 2.5 Resumo das Regras de Negócio (`RN01`–`RN08`)

| Código | Descrição |
| :--- | :--- |
| **RN01** | Impede cadastro duplicado de e-mail ou CPF/CNPJ |
| **RN02** | Valida campos obrigatórios, e-mail, CPF/CNPJ (11/14 dígitos) e senha ≥ 6 caracteres |
| **RN03** | Autentica usuários comparando a senha informada com o hash PBKDF2-SHA256 |
| **RN04** | Exige autenticação por token Bearer em todas as rotas internas |
| **RN05** | Impõe transições válidas de status (`PENDENTE → AGENDADA → EM_ROTA → COLETADA` ou `CANCELADA`) |
| **RN06** | Restringe operações por perfil (`MORADOR`, `COLETOR`, `GESTOR`) |
| **RN07** | Bloqueia conclusão de coleta com peso zerado ou negativo (`peso_coletado_kg > 0`) |
| **RN08** | Permite avaliação única (nota 1 a 5) apenas após `COLETADA` e pelo morador solicitante |

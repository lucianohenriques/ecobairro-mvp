# Documentação Técnica — Atividade Prática 3 (MVP Funcional)

**Curso:** Análise e Desenvolvimento de Sistemas  
**Disciplina:** Projetos e Práticas de Extensão II — Unidade III  
**Projeto:** EcoBairro — Plataforma de Coleta Seletiva e Descarte Sustentável  
**Aluno:** Luciano Henriques  

---

## Parte 1 – Desenvolvimento do MVP

### 1.1 Interface Desenvolvida
A interface web do **EcoBairro** foi desenvolvida com **HTML5**, **CSS3** e **JavaScript (ES6+)** seguindo a identidade visual definida na Atividade Prática 1 (paleta institucional verde floresta `#0f5132`, verde esmeralda `#15803d` e azul informativo `#0284c7`), com layout responsivo (*mobile-first*, RNF04) e retorno imediato ao usuário por meio de alertas visuais.

**Telas implementadas no MVP:**
1. **Tela de Acesso e Cadastro (`view-auth`):** autenticação por e-mail e senha, formulário completo de cadastro com CPF/CNPJ, botões rápidos para contas de demonstração e acesso direto aos ecopontos públicos.
2. **Painel Principal / Dashboard (`view-dashboard`):** cartões de KPIs (total de solicitações, pendentes, agendadas/em rota, coletadas e peso reciclado em kg), painel de **Notificações de Andamento (RF07)** e tabela de solicitações recentes.
3. **Nova Solicitação de Coleta (`view-nova-solicitacao`):** formulário para registro de pedido (RF03) com exibição dinâmica da **orientação de descarte** da categoria selecionada e pré-preenchimento do endereço do morador.
4. **Consulta, Histórico e Fila FIFO (`view-consultas`):** pesquisa em tempo real por protocolo, descrição ou morador; filtros combinados por bairro, categoria e status; alternador **Modo Fila FIFO por Bairro** (Algoritmo 3) e modais para Agendar, Concluir (com peso real) e Avaliar (1 a 5 estrelas).
5. **Ecopontos (`view-ecopontos`):** consulta pública por bairro e material aceito (RF06), além de painel exclusivo do perfil `GESTOR` para cadastrar, ativar/desativar e excluir ecopontos (RF09).
6. **Relatórios Gerenciais (`view-relatorios`):** consolidação SQL (`GROUP BY`) por bairro e por categoria de resíduo, taxa de conclusão, peso total coletado, média das avaliações e botão de exportação em **CSV** (RF10 / HU05).
7. **Visão do Banco SQL (`view-banco-dados`):** inspeção em tempo real dos registros armazenados nas 6 tabelas do banco SQLite `database/ecobairro.db`.

---

### 1.2 Funcionalidade de Cadastro
O sistema implementa persistência real em banco SQLite para os cadastros essenciais do domínio:
- **Cadastro de Usuários (`usuario`):** nome completo/razão social, CPF/CNPJ, e-mail, telefone, bairro, endereço, perfil (`MORADOR`, `COLETOR` ou `GESTOR`) e senha protegida com hash **PBKDF2-HMAC-SHA256** (100.000 iterações + *salt* aleatório).
- **Cadastro de Solicitações de Coleta (`solicitacao_coleta`):** categoria do resíduo, quantidade estimada, endereço de retirada e descrição detalhada, gerando protocolo numérico único com status inicial `PENDENTE`.
- **Registro de Atendimento (`atendimento_coleta`):** criado automaticamente quando o coletor agenda uma solicitação (gravando `id_coletor`, `data_agendada` e observação) e atualizado na conclusão com `data_conclusao` e `peso_coletado_kg`.
- **Registro de Avaliação (`avaliacao`):** nota de 1 a 5 estrelas e comentário do morador após a conclusão da coleta.
- **Cadastro de Ecopontos (`ecoponto`):** cadastro de pontos de entrega voluntária pelo perfil `GESTOR`.

Todos os cadastros possuem validação de campos obrigatórios no Front-End e no Back-End, tratamento de erros HTTP padronizado em JSON e mensagens de confirmação na interface.

---

### 1.3 Funcionalidade de Consulta
- Listagem completa com `JOIN` relacional integrando `solicitacao_coleta`, `usuario` (morador e coletor), `categoria_residuo`, `atendimento_coleta` e `avaliacao`.
- Pesquisa textual em tempo real por número de protocolo, descrição dos itens, nome do morador, bairro ou categoria.
- Filtros combináveis por **Bairro**, **Categoria** e **Status** (`PENDENTE`, `AGENDADA`, `EM_ROTA`, `COLETADA`, `CANCELADA`).
- **Modo Fila FIFO (Algoritmo 3):** ordena solicitações ativas por `ORDER BY data_solicitacao ASC` para atendimento justo por ordem de chegada.
- Consulta pública de **Ecopontos** por bairro e material aceito.

---

### 1.4 Regras de Negócio Implementadas

| Código | Regra de Negócio |
| :--- | :--- |
| **RN01** | Não permitir cadastro de usuários com e-mail ou CPF/CNPJ duplicado |
| **RN02** | Não permitir campos obrigatórios vazios, e-mail inválido, CPF/CNPJ fora do padrão (11/14 dígitos) ou senha com menos de 6 caracteres |
| **RN03** | Validar acesso por login (e-mail) e senha comparando contra hash criptográfico PBKDF2-SHA256 |
| **RN04** | Permitir acesso às telas e operações internas apenas para usuários autenticados via token de sessão |
| **RN05** | Controlar o ciclo de vida da solicitação: `PENDENTE` → `AGENDADA` → `EM_ROTA` → `COLETADA` (ou `CANCELADA` antes da conclusão) |
| **RN06** | Aplicar autorização por perfil: apenas `COLETOR`/`GESTOR` agendam e concluem coletas; apenas `GESTOR` gerencia ecopontos; `MORADOR` acessa apenas seu próprio histórico |
| **RN07** | Não permitir conclusão de coleta com peso coletado igual a zero ou negativo (`peso_coletado_kg > 0`) |
| **RN08** | Permitir avaliação (nota inteira de 1 a 5) somente uma vez por solicitação, apenas após status `COLETADA` e exclusivamente pelo morador solicitante |

---

### 1.5 Verificação com o Banco de Dados
O banco de dados real em **SQLite 3** (`database/ecobairro.db`) implementa integralmente as **5 tabelas modeladas na Atividade Prática 2** (`usuario`, `categoria_residuo`, `solicitacao_coleta`, `atendimento_coleta` e `avaliacao`) mais a tabela complementar `ecoponto` (RF06/RF09 da Atividade 1), com chaves estrangeiras ativas (`PRAGMA foreign_keys = ON`) e script equivalente em MySQL (`database/ecobairro.sql`).

**Exemplos reais de operações SQL executadas pela API (`server.py`):**

```sql
-- Inserção de usuário (Algoritmo 1)
INSERT INTO usuario (nome, cpf_cnpj, email, telefone, bairro, endereco, perfil, senha_hash)
VALUES (?, ?, ?, ?, ?, ?, ?, ?);

-- Consulta da Fila FIFO por bairro (Algoritmo 3)
SELECT s.id_solicitacao, u.nome, u.bairro, c.nome_categoria, s.status, s.data_solicitacao
FROM solicitacao_coleta s
INNER JOIN usuario u ON u.id_usuario = s.id_usuario
INNER JOIN categoria_residuo c ON c.id_categoria = s.id_categoria
WHERE s.status IN ('PENDENTE', 'AGENDADA', 'EM_ROTA')
ORDER BY s.data_solicitacao ASC;

-- Atualização de status e registro de conclusão
UPDATE solicitacao_coleta SET status = 'COLETADA' WHERE id_solicitacao = ?;
UPDATE atendimento_coleta SET data_conclusao = ?, peso_coletado_kg = ?, observacao_coletor = ?
WHERE id_solicitacao = ?;

-- Exclusão de ecoponto pelo perfil Gestor
DELETE FROM ecoponto WHERE id_ecoponto = ?;
```

---

## Parte 2 – Controle de Versão com Git e GitHub

- **Repositório GitHub:** `https://github.com/lucianohenriques/ecobairro-mvp`
- **Branch principal:** `main`
- **Histórico de commits realizados (boas práticas de versionamento incremental):**
  1. `feat: estrutura inicial do repositorio e scripts SQL (MySQL e SQLite) da Atividade 2`
  2. `feat: implementa API REST em Python com persistencia SQLite e regras de negocio`
  3. `feat: desenvolve interface web responsiva com paleta e telas das Atividades 1 e 2`
  4. `feat: integra front-end a API REST com autenticacao, fila FIFO, avaliacoes, ecopontos e relatorios`
  5. `fix: garante fechamento deterministico das conexoes SQLite via contextmanager`
  6. `test: adiciona testes de integracao da API/regras de negocio e verificador SQLite`
  7. `docs: adiciona documentacao tecnica completa no README e relatorio da Atividade 3`

*(Para evidência visual, executar `git log --oneline --stat` no terminal ou capturar a aba **Commits** no GitHub.)*

---

## Parte 3 – Documentação Técnica

### 3.1 Descrição do Projeto
- **Nome:** EcoBairro — Plataforma de Coleta Seletiva e Descarte Sustentável.
- **Objetivo:** Facilitar o agendamento de coletas seletivas domiciliares, consulta de ecopontos e acompanhamento transparente das solicitações entre cidadãos, cooperativas e poder público.
- **Problema resolvido:** Descarte irregular de recicláveis, eletrônicos e volumosos por falta de canal digital de solicitação e baixa organização logística das rotas de coleta.
- **Público-alvo:** Moradores, cooperativas de reciclagem/coletores locais e gestores públicos ambientais.

### 3.2 Tecnologias Utilizadas

| Tecnologia | Finalidade |
| :--- | :--- |
| HTML5 | Estruturação semântica das telas e formulários |
| CSS3 | Layout responsivo e identidade visual EcoBairro |
| JavaScript (ES6+) | Consumo da API REST, filtros em tempo real e exportação CSV |
| Python 3 | Servidor HTTP + API REST, regras de negócio e hash PBKDF2-SHA256 |
| SQLite 3 / MySQL | Persistência relacional real (`ecobairro.db` e scripts SQL) |
| Git / GitHub | Versionamento do código-fonte e hospedagem do repositório |

### 3.3 Estrutura do Sistema e Arquitetura
Arquitetura em camadas conforme a Unidade III: **Usuário → Interface Web (HTML/CSS/JS) → API REST (Python `server.py`) → Banco de Dados Relacional (`database/ecobairro.db`)**, separando visualização (`index.html`, `css/`, `js/`), camada de serviço/regras (`server.py`, `backend/db.py`), banco de dados (`database/`), testes (`tests/`) e documentação (`README.md`, `docs/`).

### 3.4 Instruções de Execução
1. **Pré-requisitos:** Python 3.10+ instalado (sem bibliotecas externas), Git e navegador web atualizado.
2. **Execução:**
   ```bash
   git clone https://github.com/lucianohenriques/ecobairro-mvp.git
   cd ecobairro-mvp
   python server.py
   ```
3. **Acesso:** abrir `http://127.0.0.1:8000` no navegador.
4. **Configuração do banco:** o banco `database/ecobairro.db` é criado e populado automaticamente a partir de `database/ecobairro_sqlite.sql` na primeira execução (sem necessidade de credenciais externas). Para uso em MySQL/MariaDB, executar `database/ecobairro.sql` com usuário contendo privilégios de `CREATE, SELECT, INSERT, UPDATE, DELETE` em `ecobairro_db`.
5. **Verificação e testes:**
   ```bash
   python -m unittest tests/test_mvp.py -v
   python database/verificar_banco.py
   ```

---

## Evidências Obrigatórias

- [x] **Link do repositório GitHub:** `https://github.com/lucianohenriques/ecobairro-mvp`
- [x] **Captura do Banco de Dados com Registros:** anexada abaixo (`evidencias/05-banco-sql-completo.png`, `05a` e `05b`).
- [x] **Capturas da Interface Funcional:** anexadas abaixo (`evidencias/01` a `04`).
- [x] **Histórico de Commits no GitHub:** anexado abaixo (`evidencias/06-github-commits.png`).

### Evidência 1 — Tela de Acesso e Cadastro (RF01, RF02, RN01–RN03)
![Tela de Login e Cadastro do EcoBairro](evidencias/01-login-cadastro.png)

### Evidência 2 — Painel Inicial com KPIs e Notificações de Andamento (RF07)
![Painel Geral do EcoBairro](evidencias/02-painel-dashboard.png)

### Evidência 3 — Consulta e Fila de Atendimento FIFO por Bairro (RF04, RF05, RF08 / Algoritmo 3)
![Fila FIFO de Solicitações](evidencias/03-fila-fifo-coletas.png)

### Evidência 4 — Relatórios Gerenciais por Bairro e Categoria com Exportação CSV (RF10 / HU05)
![Relatórios Gerenciais](evidencias/04-relatorios-gerenciais.png)

### Evidência 5 — Verificação do Banco de Dados SQLite Real (6 Tabelas Populadas)
![Banco SQLite - Parte 1 (USUARIO e CATEGORIA_RESIDUO)](evidencias/05a-banco-sql-parte1.png)
![Banco SQLite - Parte 2 (SOLICITACAO_COLETA, ATENDIMENTO_COLETA, AVALIACAO e ECOPONTO)](evidencias/05b-banco-sql-parte2.png)

### Evidência 6 — Histórico de Commits Publicado no GitHub
![Histórico de Commits no GitHub](evidencias/06-github-commits.png)

# Documento de Extensão e Validação — Projeto EcoBairro (v1.0)

**Curso:** Análise e Desenvolvimento de Sistemas  
**Disciplina:** Projetos e Práticas de Extensão II (PPEII) — Unidade IV (Atividade Final)  
**Projeto:** EcoBairro — Plataforma de Coleta Seletiva e Descarte Sustentável  
**Autor:** Luciano Henriques  
**Repositório GitHub:** https://github.com/lucianohenriques/ecobairro-mvp  

---

## 2.5 Problema Social Identificado

### Situação Observada
Em bairros urbanos residenciais, observa-se recorrente dificuldade da população em dar destinação correta a resíduos recicláveis em grande volume (papelão, plástico, vidro, metal), resíduos eletroeletrônicos (monitores, cabos, pilhas) e materiais volumosos (móveis inservíveis). Mesmo onde existem cooperativas de reciclagem ou pontos de entrega voluntária (ecopontos), a comunicação entre moradores e equipes de coleta é fragmentada ou inexistente.

### Dificuldades Encontradas
- **Ausência de canal digital acessível** para que o morador solicite o recolhimento domiciliar e saiba quando o caminhão passará;
- **Falta de orientação clara** sobre como higienizar, separar e acondicionar cada tipo de resíduo, comprometendo o aproveitamento do material;
- **Rotas de coleta desorganizadas** nas cooperativas, que realizam deslocamentos sem previsão de volume ou prioridade por bairro;
- **Carência de indicadores estruturados** para que secretarias municipais identifiquem bairros com maior demanda ou volume reciclado.

### Consequências para o Público Envolvido
- **Para os moradores:** descarte irregular em calçadas e terrenos baldios, acúmulo de lixo, mau cheiro, obstrução de drenagem urbana (bueiros) e proliferação de vetores de doenças;
- **Para as cooperativas e catadores:** perda de matéria-prima limpa de maior valor econômico e desperdício de combustível/tempo em trajetos ociosos;
- **Para o poder público:** aumento dos custos com limpeza corretiva urbana e envio desnecessário de materiais recicláveis para aterros sanitários.

---

## 2.6 Público Beneficiado

Considerando um cenário realista de **implantação piloto em 3 bairros urbanos** (conforme modelado na base inicial do sistema: *Centro*, *Jardim Primavera* e *Vila Nova*), estima-se o seguinte alcance social direto:

| Grupo Beneficiado | Quantidade Estimada (Piloto) | Perfil dos Usuários | Necessidades Atendidas pelo EcoBairro |
| :--- | :--- | :--- | :--- |
| **Moradores e Famílias** | ~1.500 a 3.000 pessoas (~500 a 1.000 domicílios) | Cidadãos residentes nos bairros atendidos, incluindo usuários com pouca familiaridade tecnológica | Agendar coleta em menos de 2 minutos, consultar orientação de descarte, localizar ecopontos e acompanhar status |
| **Cooperativas e Coletores Locais** | 1 a 3 cooperativas (~15 a 40 trabalhadores) | Agentes de coleta seletiva e coordenadores operacionais de rota | Receber solicitações organizadas por bairro em **fila FIFO**, planejar rotas e registrar peso real coletado |
| **Gestores Públicos / Meio Ambiente** | 1 secretaria municipal (~5 a 10 gestores técnicos) | Analistas e gestores ambientais responsáveis por resíduos sólidos | Cadastrar/gerenciar ecopontos, acompanhar KPIs por bairro/categoria e exportar relatórios CSV para políticas públicas |

---

## 2.7 Impacto Esperado

A adoção contínua da plataforma **EcoBairro v1.0** projeta transformações concretas em quatro eixos de extensão universitária:

1. **Impacto Ambiental:** redução direta do descarte irregular em vias públicas e aumento estimado de pelo menos **30%** na taxa de recolhimento organizado de recicláveis e eletrônicos nos primeiros seis meses de operação piloto, desviando toneladas de resíduos de aterros sanitários.
2. **Impacto Econômico e Geração de Renda:** fortalecimento das cooperativas locais por meio do recebimento de materiais mais limpos e pré-separados (com orientação no ato da solicitação) e otimização logística pelo agrupamento de coletas por bairro em ordem FIFO.
3. **Transparência e Governança Comunitária:** rastreabilidade completa do ciclo de cada solicitação (`Pendente → Agendada → Em Rota → Coletada`), notificações visíveis no painel do cidadão (RF07), avaliação de qualidade (1 a 5 estrelas) e relatórios gerenciais exportáveis (RF10).
4. **Inclusão Digital e Acessibilidade:** interface responsiva (*mobile-first*), leve (sem bibliotecas pesadas), legível e intuitiva — utilizável tanto em computadores quanto em smartphones de entrada.

---

## 2.8 Evidências da Validação da Solução

### Metodologia de Validação Aplicada
Para validar tecnicamente e funcionalmente o sistema **EcoBairro v1.0**, foi executada uma bateria formal de **12 Casos de Teste (`TC01` a `TC12`)** simulando as jornadas completas dos 3 perfis reais de uso (**Morador**, **Coletor** e **Gestor**), combinando:
- **Testes automatizados de integração (`tests/test_mvp.py`)** executando requisições HTTP reais contra `server.py` e banco SQLite 3 isolado;
- **Testes exploratórios de interface e responsividade** no navegador Google Chrome (`1366×900`), verificando zero erros JavaScript/HTTP nos fluxos de cadastro, login, agendamento FIFO, relatórios com gráficos e inspeção das 6 tabelas SQL;
- **Verificação direta da persistência SQLite (`database/verificar_banco.py`)**.

### Matriz de Casos de Teste Executados (12/12 Aprovados)

| Caso | Perfil / Requisito | Cenário Validado | Resultado Esperado | Resultado Obtido | Status |
| :--- | :--- | :--- | :--- | :--- | :---: |
| **TC01** | Visitante (RF06 / RN04) | Acesso a `/api/solicitacoes` sem login e consulta a `/api/ecopontos` | Bloquear rota privada (401/RN04) e liberar Ecopontos (200) | 401 (`RN04`) na rota privada; 200 nos Ecopontos | ✅ APROVADO |
| **TC02** | Cadastro (RF01 / RN02) | Envio de formulário vazio e CPF inválido (`12345`) | Recusar com HTTP 400 e mensagem `RN02` | HTTP 400 (`RN02`) em ambos os cenários | ✅ APROVADO |
| **TC03** | Cadastro (RF01 / RN01) | Tentativa de cadastro com e-mail ou CPF já existente | Recusar duplicidade com HTTP 409 (`RN01`) | HTTP 409 (`RN01`) para e-mail e CPF duplicados | ✅ APROVADO |
| **TC04** | Morador (RF01 / RF02 / RN03) | Novo cadastro, armazenamento com hash PBKDF2, login errado e login correto | HTTP 201 no cadastro, 401 (`RN03`) na senha errada e 200 na correta | Fluxo validado; senha protegida em PBKDF2 | ✅ APROVADO |
| **TC05** | Morador (RF03 / Alg. 2) | Abertura de solicitação de coleta de Vidro | Gerar protocolo numérico `#` com status `PENDENTE` | HTTP 201, protocolo gerado com status `PENDENTE` | ✅ APROVADO |
| **TC06** | Morador (RF04 / RN06) | Isolamento do histórico e tentativa de agendar coleta ou criar ecoponto | Exibir apenas pedidos do próprio morador e bloquear ações (403/RN06) | Isolamento confirmado; HTTP 403 (`RN06`) nas ações | ✅ APROVADO |
| **TC07** | Coletor (RF08 / Alg. 3) | Consulta da fila pendente em modo **FIFO** (`?modo=fila`) | Retornar solicitações ordenadas da mais antiga para a mais nova | Ordem cronológica crescente (`ASC`) confirmada | ✅ APROVADO |
| **TC08** | Coletor (RF05 / RN05) | Bloqueio de conclusão sem agendar + ciclo `PENDENTE → AGENDADA → EM_ROTA → COLETADA` | Recusar salto de estado (400/RN05) e concluir ciclo válido | Salto bloqueado (`RN05`); ciclo completo OK | ✅ APROVADO |
| **TC09** | Coletor (RN07) | Tentativa de concluir coleta com peso `0` e `-3.5 kg` | Recusar com HTTP 400 (`RN07`) | HTTP 400 (`RN07`) para ambos valores inválidos | ✅ APROVADO |
| **TC10** | Morador (RN05 / RN06) | Cancelar solicitação `PENDENTE` própria vs. tentar cancelar `AGENDADA` | Permitir cancelar `PENDENTE` (200) e bloquear `AGENDADA` (400/RN05) | Cancelamento pendente OK; agendada bloqueada | ✅ APROVADO |
| **TC11** | Morador (Tabela `avaliacao` / RN08) | Avaliar antes de concluir, avaliar após `COLETADA` e tentar reavaliar | Bloquear pré-coleta (400), aceitar 1ª nota (201) e bloquear 2ª (409) | Todas as 3 verificações da `RN08` aprovadas | ✅ APROVADO |
| **TC12** | Gestor (RF09 / RF10) | `INSERT`, `UPDATE`, `DELETE` de Ecoponto + Relatórios + Inspeção das 6 tabelas | Persistência real completa e retorno das 6 tabelas SQLite | CRUD completo e agregações validados (200/201) | ✅ APROVADO |

### Evidências Visuais de Execução e Testes

#### 1. Execução Real dos 12 Testes Automatizados e Verificação SQLite
![Testes Automatizados 12/12 Aprovados](evidencias/07-testes-automatizados.png)

#### 2. Interface em Funcionamento — Painel, Fila FIFO, Relatórios v1.0 e Ecopontos
![Painel Geral](evidencias/02-painel-dashboard.png)
![Fila FIFO](evidencias/03-fila-fifo-coletas.png)
![Relatórios Gerenciais v1.0](evidencias/04-relatorios-gerenciais.png)
![Ecopontos](evidencias/08-ecopontos-gestao.png)

#### 3. Persistência Real no Banco SQLite (`ecobairro.db` — 6 Tabelas) e GitHub
![Banco SQLite Completo](evidencias/05-banco-sql-completo.png)
![Histórico de Commits no GitHub](evidencias/06-github-commits.png)

---

### Instrumento Preparado para Validação Contínua em Campo (Implantação Piloto)
Para a continuidade extensionista junto aos moradores e cooperativas após a entrega acadêmica, fica estruturado o seguinte questionário de avaliação de usabilidade e impacto (escala 1 a 5):
1. *A facilidade para solicitar uma coleta seletiva pelo EcoBairro atende às suas necessidades diárias?* (1 a 5)
2. *As orientações de separação por categoria de resíduo ajudaram a preparar melhor o material?* (1 a 5)
3. *O acompanhamento do status da coleta trouxe mais confiança e transparência ao serviço?* (1 a 5)
4. *A consulta de ecopontos próximos facilitou o descarte voluntário no bairro?* (1 a 5)
5. *Sugestão aberta:* Quais melhorias ou novos tipos de resíduos você gostaria de ver na próxima versão?

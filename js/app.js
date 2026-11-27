/**
 * Controlador Front-End do MVP EcoBairro.
 * Integra as telas HTML/CSS à API REST Python + SQLite e aplica validações de UX.
 */

let usuarioLogado = null;
let categoriasCache = [];
let ultimoRelatorio = null;
let feedbackTimer = null;

document.addEventListener('DOMContentLoaded', async () => {
  configurarEventos();
  await carregarCategorias();
  await restaurarSessao();
});

// ------------------------------------------------------------------
// Utilitários de UI e Formatação
// ------------------------------------------------------------------
function escapeHtml(valor) {
  if (valor === null || valor === undefined) return '';
  return String(valor)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');
}

function exibirFeedback(mensagem, tipo = 'success') {
  const box = document.getElementById('feedback-box');
  box.textContent = mensagem;
  box.className = `alert alert-${tipo}`;
  box.classList.remove('hidden');
  if (feedbackTimer) clearTimeout(feedbackTimer);
  feedbackTimer = setTimeout(() => box.classList.add('hidden'), 5500);
}

function formatarDataHora(sqlDatetime) {
  if (!sqlDatetime) return '-';
  const limpo = String(sqlDatetime).replace('T', ' ');
  const [dataParte, horaParte] = limpo.split(' ');
  const partes = (dataParte || '').split('-');
  const dataBr = partes.length === 3 ? `${partes[2]}/${partes[1]}/${partes[0]}` : dataParte;
  if (horaParte) {
    return `${dataBr} ${horaParte.slice(0, 5)}`;
  }
  return dataBr;
}

function formatarStatus(status) {
  const mapa = {
    PENDENTE: 'Pendente',
    AGENDADA: 'Agendada',
    EM_ROTA: 'Em Rota',
    COLETADA: 'Coletada',
    CANCELADA: 'Cancelada',
  };
  return mapa[status] || status;
}

function abrirModal(idModal) {
  document.getElementById(idModal).classList.remove('hidden');
}

function fecharModal(idModal) {
  document.getElementById(idModal).classList.add('hidden');
}

// ------------------------------------------------------------------
// Sessão e Navegação
// ------------------------------------------------------------------
async function restaurarSessao() {
  if (!EcoAPI.getToken()) {
    atualizarHeaderSessao();
    navegarPara('auth');
    return;
  }

  try {
    const { usuario } = await EcoAPI.me();
    usuarioLogado = usuario;
    atualizarHeaderSessao();
    await navegarPara('dashboard');
  } catch {
    EcoAPI.setToken(null);
    usuarioLogado = null;
    atualizarHeaderSessao();
    await navegarPara('auth');
  }
}

function atualizarHeaderSessao() {
  const logado = Boolean(usuarioLogado);
  document.getElementById('public-nav').classList.toggle('hidden', logado);
  document.getElementById('main-nav').classList.toggle('hidden', !logado);
  document.getElementById('user-session').classList.toggle('hidden', !logado);
  document.getElementById('btn-voltar-auth').classList.toggle('hidden', logado);

  if (logado) {
    const primeiroNome = usuarioLogado.nome.split(' ')[0];
    document.getElementById('user-greeting').textContent =
      `Olá, ${primeiroNome} (${usuarioLogado.perfil})`;

    const ehOperacional =
      usuarioLogado.perfil === 'COLETOR' || usuarioLogado.perfil === 'GESTOR';

    document.getElementById('toggle-fifo-wrapper').classList.toggle('hidden', !ehOperacional);
    document.getElementById('filtro-modo-fila').checked = usuarioLogado.perfil === 'COLETOR';

    document.getElementById('card-gestao-ecoponto').classList.toggle(
      'hidden',
      usuarioLogado.perfil !== 'GESTOR'
    );

    const navConsultas = document.getElementById('nav-consultas');
    navConsultas.textContent = ehOperacional ? 'Fila & Coletas' : 'Minhas Coletas';
  }
}

async function navegarPara(viewName) {
  const viewsPublicas = new Set(['auth', 'ecopontos']);
  if (!usuarioLogado && !viewsPublicas.has(viewName)) {
    exibirFeedback('Acesso negado (RN04): Realize login para acessar esta tela.', 'error');
    viewName = 'auth';
  }

  document.querySelectorAll('.view-section').forEach((sec) => sec.classList.add('hidden'));
  document.querySelectorAll('.nav-btn').forEach((btn) => {
    btn.classList.toggle('active', btn.dataset.view === viewName);
  });

  const target = document.getElementById(`view-${viewName}`);
  if (target) target.classList.remove('hidden');

  if (viewName === 'dashboard') await renderizarDashboard();
  if (viewName === 'consultas') await renderizarConsultas();
  if (viewName === 'ecopontos') await renderizarEcopontos();
  if (viewName === 'relatorios') await renderizarRelatorios();
  if (viewName === 'banco-dados') await renderizarInspecaoBanco();

  if (viewName === 'nova-solicitacao' && usuarioLogado) {
    const campoEndereco = document.getElementById('sol-endereco');
    if (!campoEndereco.value.trim()) {
      campoEndereco.value = `${usuarioLogado.endereco} - ${usuarioLogado.bairro}`;
    }
  }
}

async function carregarCategorias() {
  try {
    const { categorias } = await EcoAPI.listarCategorias();
    categoriasCache = categorias || [];

    const selectCadastro = document.getElementById('sol-categoria');
    const selectFiltro = document.getElementById('filtro-categoria');

    selectCadastro.innerHTML = '<option value="">Selecione a categoria...</option>';
    selectFiltro.innerHTML = '<option value="">Todas as Categorias</option>';

    categoriasCache.forEach((cat) => {
      const opt1 = `<option value="${cat.id_categoria}">${escapeHtml(cat.nome_categoria)}</option>`;
      selectCadastro.innerHTML += opt1;
      selectFiltro.innerHTML += opt1;
    });
  } catch (err) {
    exibirFeedback(err.message, 'error');
  }
}

// ------------------------------------------------------------------
// Configuração de Eventos
// ------------------------------------------------------------------
function configurarEventos() {
  // Navegação principal e atalhos
  document.querySelectorAll('.nav-btn').forEach((btn) => {
    btn.addEventListener('click', () => navegarPara(btn.dataset.view));
  });

  document.querySelectorAll('[data-goto]').forEach((btn) => {
    btn.addEventListener('click', () => navegarPara(btn.dataset.goto));
  });

  document.getElementById('brand-home').addEventListener('click', () => {
    navegarPara(usuarioLogado ? 'dashboard' : 'auth');
  });

  // Botões de contas de demonstração
  document.querySelectorAll('.btn-demo').forEach((btn) => {
    btn.addEventListener('click', () => {
      document.getElementById('login-email').value = btn.dataset.email;
      document.getElementById('login-senha').value = '123456';
      document.getElementById('form-login').requestSubmit();
    });
  });

  // Logout
  document.getElementById('btn-logout').addEventListener('click', async () => {
    try {
      await EcoAPI.logout();
    } catch {
      // ignora erro de rede ao sair
    }
    EcoAPI.setToken(null);
    usuarioLogado = null;
    atualizarHeaderSessao();
    await navegarPara('auth');
    exibirFeedback('Sessão encerrada com sucesso.', 'success');
  });

  // Login (RF02 / RN03)
  document.getElementById('form-login').addEventListener('submit', async (e) => {
    e.preventDefault();
    const email = document.getElementById('login-email').value.trim();
    const senha = document.getElementById('login-senha').value;

    if (!email || !senha.trim()) {
      exibirFeedback('Erro (RN02): Informe e-mail e senha para entrar.', 'error');
      return;
    }

    try {
      const res = await EcoAPI.login(email, senha);
      EcoAPI.setToken(res.token);
      usuarioLogado = res.usuario;
      atualizarHeaderSessao();
      e.target.reset();
      await navegarPara('dashboard');
      exibirFeedback(res.mensagem, 'success');
    } catch (err) {
      exibirFeedback(err.message, 'error');
    }
  });

  // Cadastro de Usuário (RF01 / Algoritmo 1 / RN01 / RN02)
  document.getElementById('form-cadastro').addEventListener('submit', async (e) => {
    e.preventDefault();
    const payload = {
      nome: document.getElementById('cad-nome').value.trim(),
      cpf_cnpj: document.getElementById('cad-cpf-cnpj').value.trim(),
      email: document.getElementById('cad-email').value.trim(),
      telefone: document.getElementById('cad-telefone').value.trim(),
      bairro: document.getElementById('cad-bairro').value.trim(),
      perfil: document.getElementById('cad-perfil').value,
      endereco: document.getElementById('cad-endereco').value.trim(),
      senha: document.getElementById('cad-senha').value,
    };

    if (
      !payload.nome ||
      !payload.cpf_cnpj ||
      !payload.email ||
      !payload.telefone ||
      !payload.bairro ||
      !payload.endereco ||
      !payload.senha.trim()
    ) {
      exibirFeedback('Erro (RN02): Todos os campos obrigatórios devem ser preenchidos.', 'error');
      return;
    }

    try {
      const res = await EcoAPI.register(payload);
      EcoAPI.setToken(res.token);
      usuarioLogado = res.usuario;
      atualizarHeaderSessao();
      e.target.reset();
      await navegarPara('dashboard');
      exibirFeedback(res.mensagem, 'success');
    } catch (err) {
      exibirFeedback(err.message, 'error');
    }
  });

  // Orientação de descarte ao escolher categoria
  document.getElementById('sol-categoria').addEventListener('change', (e) => {
    const id = Number(e.target.value);
    const cat = categoriasCache.find((c) => c.id_categoria === id);
    const box = document.getElementById('orientacao-descarte-box');
    const txt = document.getElementById('orientacao-descarte-texto');
    if (cat) {
      txt.textContent = cat.orientacao_descarte;
      box.classList.remove('hidden');
    } else {
      box.classList.add('hidden');
    }
  });

  // Nova Solicitação de Coleta (RF03 / Algoritmo 2)
  document.getElementById('form-solicitacao').addEventListener('submit', async (e) => {
    e.preventDefault();
    const payload = {
      id_categoria: document.getElementById('sol-categoria').value,
      quantidade_estimada: document.getElementById('sol-quantidade').value.trim(),
      endereco_coleta: document.getElementById('sol-endereco').value.trim(),
      descricao_itens: document.getElementById('sol-descricao').value.trim(),
    };

    if (
      !payload.id_categoria ||
      !payload.quantidade_estimada ||
      !payload.endereco_coleta ||
      !payload.descricao_itens
    ) {
      exibirFeedback('Erro (RN02): Preencha todos os campos da solicitação.', 'error');
      return;
    }

    try {
      const res = await EcoAPI.criarSolicitacao(payload);
      e.target.reset();
      document.getElementById('orientacao-descarte-box').classList.add('hidden');
      await navegarPara('consultas');
      exibirFeedback(res.mensagem, 'success');
    } catch (err) {
      exibirFeedback(err.message, 'error');
    }
  });

  // Filtros de Consulta / Fila FIFO
  document.getElementById('filtro-busca').addEventListener('input', renderizarConsultas);
  document.getElementById('filtro-bairro').addEventListener('change', renderizarConsultas);
  document.getElementById('filtro-categoria').addEventListener('change', renderizarConsultas);
  document.getElementById('filtro-status').addEventListener('change', renderizarConsultas);
  document.getElementById('filtro-modo-fila').addEventListener('change', renderizarConsultas);

  // Filtros de Ecopontos
  document.getElementById('eco-filtro-bairro').addEventListener('input', renderizarEcopontos);
  document.getElementById('eco-filtro-material').addEventListener('input', renderizarEcopontos);

  // Cadastro de Ecoponto (Gestor — RF09)
  document.getElementById('form-ecoponto').addEventListener('submit', async (e) => {
    e.preventDefault();
    const payload = {
      nome: document.getElementById('eco-nome').value.trim(),
      bairro: document.getElementById('eco-bairro').value.trim(),
      endereco: document.getElementById('eco-endereco').value.trim(),
      horario_funcionamento: document.getElementById('eco-horario').value.trim(),
      materiais_aceitos: document.getElementById('eco-materiais').value.trim(),
    };

    try {
      const res = await EcoAPI.criarEcoponto(payload);
      e.target.reset();
      await renderizarEcopontos();
      exibirFeedback(res.mensagem, 'success');
    } catch (err) {
      exibirFeedback(err.message, 'error');
    }
  });

  // Modais: fechar
  document.querySelectorAll('[data-close-modal]').forEach((btn) => {
    btn.addEventListener('click', () => fecharModal(btn.dataset.closeModal));
  });

  // Modal Agendar (Algoritmo 3)
  document.getElementById('form-modal-agendar').addEventListener('submit', async (e) => {
    e.preventDefault();
    const id = document.getElementById('agendar-id').value;
    const data_agendada = document.getElementById('agendar-data').value;
    const observacao_coletor = document.getElementById('agendar-obs').value.trim();

    try {
      const res = await EcoAPI.agendarSolicitacao(id, { data_agendada, observacao_coletor });
      fecharModal('modal-agendar');
      e.target.reset();
      await renderizarConsultas();
      exibirFeedback(res.mensagem, 'success');
    } catch (err) {
      exibirFeedback(err.message, 'error');
    }
  });

  // Modal Concluir (Algoritmo 3 + RN07)
  document.getElementById('form-modal-concluir').addEventListener('submit', async (e) => {
    e.preventDefault();
    const id = document.getElementById('concluir-id').value;
    const peso_coletado_kg = document.getElementById('concluir-peso').value;
    const observacao_coletor = document.getElementById('concluir-obs').value.trim();

    try {
      const res = await EcoAPI.concluirSolicitacao(id, { peso_coletado_kg, observacao_coletor });
      fecharModal('modal-concluir');
      e.target.reset();
      await renderizarConsultas();
      exibirFeedback(res.mensagem, 'success');
    } catch (err) {
      exibirFeedback(err.message, 'error');
    }
  });

  // Modal Avaliar (Tabela AVALIACAO + RN08)
  document.getElementById('form-modal-avaliar').addEventListener('submit', async (e) => {
    e.preventDefault();
    const id = document.getElementById('avaliar-id').value;
    const nota = Number(document.getElementById('avaliar-nota').value);
    const comentario = document.getElementById('avaliar-comentario').value.trim();

    try {
      const res = await EcoAPI.avaliarSolicitacao(id, { nota, comentario });
      fecharModal('modal-avaliar');
      e.target.reset();
      await renderizarConsultas();
      exibirFeedback(res.mensagem, 'success');
    } catch (err) {
      exibirFeedback(err.message, 'error');
    }
  });

  // Relatórios CSV e Impressão
  document.getElementById('btn-exportar-csv').addEventListener('click', exportarRelatorioCSV);
  document.getElementById('btn-imprimir-relatorio').addEventListener('click', () => window.print());

  // Banco SQL
  document.getElementById('btn-refresh-db').addEventListener('click', renderizarInspecaoBanco);
  document.getElementById('btn-reset-db').addEventListener('click', async () => {
    try {
      const res = await EcoAPI.resetarBanco();
      if (!res.sessao_mantida) {
        EcoAPI.setToken(null);
        usuarioLogado = null;
        atualizarHeaderSessao();
        await navegarPara('auth');
      } else {
        await renderizarInspecaoBanco();
      }
      exibirFeedback(res.mensagem, 'success');
    } catch (err) {
      exibirFeedback(err.message, 'error');
    }
  });
}

// ------------------------------------------------------------------
// Renderização: Dashboard (RF07 Notificações + KPIs)
// ------------------------------------------------------------------
async function renderizarDashboard() {
  try {
    const { solicitacoes } = await EcoAPI.listarSolicitacoes();
    const ehMorador = usuarioLogado.perfil === 'MORADOR';

    document.getElementById('dashboard-titulo').textContent = ehMorador
      ? `Painel do Morador — ${usuarioLogado.bairro}`
      : `Painel ${usuarioLogado.perfil === 'COLETOR' ? 'da Cooperativa' : 'do Gestor Ambiental'}`;

    document.getElementById('dashboard-subtitulo').textContent = ehMorador
      ? 'Acompanhe o andamento das suas solicitações e agende novas coletas em menos de 2 minutos.'
      : 'Visão consolidada das solicitações registradas na plataforma EcoBairro.';

    const total = solicitacoes.length;
    const pendentes = solicitacoes.filter((s) => s.status === 'PENDENTE').length;
    const ativas = solicitacoes.filter((s) => s.status === 'AGENDADA' || s.status === 'EM_ROTA').length;
    const coletadas = solicitacoes.filter((s) => s.status === 'COLETADA').length;
    const pesoTotal = solicitacoes.reduce((acc, s) => acc + (Number(s.peso_coletado_kg) || 0), 0);

    document.getElementById('kpi-total').textContent = total;
    document.getElementById('kpi-pendentes').textContent = pendentes;
    document.getElementById('kpi-ativas').textContent = ativas;
    document.getElementById('kpi-coletadas').textContent = coletadas;
    document.getElementById('kpi-peso').textContent = pesoTotal.toFixed(1).replace('.', ',');

    // Notificações de andamento (RF07)
    const notifBox = document.getElementById('notificacoes-box');
    const avisos = [];
    solicitacoes.forEach((s) => {
      if (s.status === 'AGENDADA' && s.data_agendada) {
        avisos.push(
          `Protocolo #${s.id_solicitacao} (${s.nome_categoria}): coleta agendada para ${formatarDataHora(s.data_agendada)}.`
        );
      } else if (s.status === 'EM_ROTA') {
        avisos.push(
          `Protocolo #${s.id_solicitacao} (${s.nome_categoria}): equipe de coleta está EM ROTA para retirada.`
        );
      } else if (ehMorador && s.status === 'COLETADA' && !s.id_avaliacao) {
        avisos.push(
          `Protocolo #${s.id_solicitacao}: coleta concluída! Acesse "Minhas Coletas" para avaliar o atendimento.`
        );
      }
    });

    if (avisos.length > 0) {
      notifBox.innerHTML = `
        <strong>🔔 Notificações de Andamento (RF07):</strong>
        <ul>${avisos.slice(0, 4).map((msg) => `<li>${escapeHtml(msg)}</li>`).join('')}</ul>
      `;
      notifBox.classList.remove('hidden');
    } else {
      notifBox.classList.add('hidden');
    }

    const tbody = document.getElementById('tabela-recentes');
    if (solicitacoes.length === 0) {
      tbody.innerHTML =
        '<tr><td colspan="7" style="text-align:center;">Nenhuma solicitação registrada ainda.</td></tr>';
      return;
    }

    tbody.innerHTML = solicitacoes
      .slice(0, 6)
      .map((item) => {
        const infoData = item.data_conclusao
          ? `Concluída: ${formatarDataHora(item.data_conclusao)}`
          : item.data_agendada
          ? `Prevista: ${formatarDataHora(item.data_agendada)}`
          : 'Aguardando rota';
        return `
          <tr>
            <td><strong>#${item.id_solicitacao}</strong></td>
            <td>${escapeHtml(item.nome_morador)}<br><small style="color:#52606d">${escapeHtml(item.bairro_morador)}</small></td>
            <td>${escapeHtml(item.nome_categoria)}</td>
            <td>${escapeHtml(item.quantidade_estimada)}</td>
            <td>${formatarDataHora(item.data_solicitacao)}</td>
            <td><small>${escapeHtml(infoData)}</small></td>
            <td><span class="badge badge-${item.status}">${formatarStatus(item.status)}</span></td>
          </tr>
        `;
      })
      .join('');
  } catch (err) {
    exibirFeedback(err.message, 'error');
  }
}

// ------------------------------------------------------------------
// Renderização: Consultas & Fila FIFO (Algoritmos 3 e 4)
// ------------------------------------------------------------------
async function renderizarConsultas() {
  const busca = document.getElementById('filtro-busca').value.trim();
  const bairroSelect = document.getElementById('filtro-bairro');
  const bairroAtual = bairroSelect.value;
  const categoria = document.getElementById('filtro-categoria').value;
  const status = document.getElementById('filtro-status').value;
  const modoFila = document.getElementById('filtro-modo-fila').checked;

  const ehOperacional =
    usuarioLogado.perfil === 'COLETOR' || usuarioLogado.perfil === 'GESTOR';

  document.getElementById('consultas-titulo').textContent =
    ehOperacional && modoFila
      ? 'Fila de Atendimento por Bairro (FIFO — Mais Antigas Primeiro)'
      : ehOperacional
      ? 'Gestão Completa de Solicitações'
      : 'Minhas Solicitações de Coleta';

  try {
    const res = await EcoAPI.listarSolicitacoes({
      busca,
      bairro: bairroAtual,
      categoria,
      status,
      modo: ehOperacional && modoFila ? 'fila' : '',
    });

    // Atualiza opções de bairro preservando seleção atual
    if (res.bairros_disponiveis) {
      bairroSelect.innerHTML =
        '<option value="">Todos os Bairros</option>' +
        res.bairros_disponiveis
          .map(
            (b) =>
              `<option value="${escapeHtml(b)}" ${b === bairroAtual ? 'selected' : ''}>${escapeHtml(b)}</option>`
          )
          .join('');
    }

    const lista = res.solicitacoes || [];
    const tbody = document.getElementById('tabela-consultas');

    if (lista.length === 0) {
      tbody.innerHTML =
        '<tr><td colspan="7" style="text-align:center;">Nenhuma solicitação encontrada para os filtros selecionados.</td></tr>';
      return;
    }

    tbody.innerHTML = lista
      .map((item, idx) => {
        const acoes = [];
        if (ehOperacional) {
          if (item.status === 'PENDENTE') {
            acoes.push(
              `<button class="btn btn-secondary btn-xs" onclick="abrirModalAgendar(${item.id_solicitacao})">Agendar</button>`
            );
            acoes.push(
              `<button class="btn btn-outline btn-xs" onclick="cancelarSolicitacao(${item.id_solicitacao})">Cancelar</button>`
            );
          } else if (item.status === 'AGENDADA') {
            acoes.push(
              `<button class="btn btn-info btn-xs" onclick="marcarEmRota(${item.id_solicitacao})">Em Rota</button>`
            );
            acoes.push(
              `<button class="btn btn-primary btn-xs" onclick="abrirModalConcluir(${item.id_solicitacao})">Concluir</button>`
            );
          } else if (item.status === 'EM_ROTA') {
            acoes.push(
              `<button class="btn btn-primary btn-xs" onclick="abrirModalConcluir(${item.id_solicitacao})">Concluir</button>`
            );
          }
        } else {
          if (item.status === 'PENDENTE') {
            acoes.push(
              `<button class="btn btn-danger btn-xs" onclick="cancelarSolicitacao(${item.id_solicitacao})">Cancelar</button>`
            );
          } else if (item.status === 'COLETADA' && !item.id_avaliacao) {
            acoes.push(
              `<button class="btn btn-warning btn-xs" onclick="abrirModalAvaliar(${item.id_solicitacao})">★ Avaliar</button>`
            );
          }
        }

        if (item.avaliacao_nota) {
          acoes.push(
            `<span class="stars" title="${escapeHtml(item.avaliacao_comentario || '')}">${'★'.repeat(item.avaliacao_nota)} (${item.avaliacao_nota}/5)</span>`
          );
        }

        const posicaoFifo =
          ehOperacional && modoFila ? `<br><small style="color:#15803d">#${idx + 1} na fila</small>` : '';

        const detalhesAtendimento = [];
        detalhesAtendimento.push(`Abertura: ${formatarDataHora(item.data_solicitacao)}`);
        if (item.data_agendada) {
          detalhesAtendimento.push(`Agendada: ${formatarDataHora(item.data_agendada)}`);
        }
        if (item.data_conclusao) {
          detalhesAtendimento.push(`Concluída: ${formatarDataHora(item.data_conclusao)}`);
        }
        if (item.nome_coletor) {
          detalhesAtendimento.push(`Coletor: ${item.nome_coletor}`);
        }
        if (item.observacao_coletor) {
          detalhesAtendimento.push(`Obs.: ${item.observacao_coletor}`);
        }

        const pesoInfo = item.peso_coletado_kg
          ? `<br><strong style="color:#0f5132">Real: ${Number(item.peso_coletado_kg).toFixed(2)} kg</strong>`
          : '';

        return `
          <tr>
            <td><strong>#${item.id_solicitacao}</strong>${posicaoFifo}</td>
            <td>
              <strong>${escapeHtml(item.nome_morador)}</strong><br>
              <small style="color:#52606d">${escapeHtml(item.bairro_morador)} • ${escapeHtml(item.telefone_morador)}</small><br>
              <small style="color:#52606d">${escapeHtml(item.endereco_coleta)}</small>
            </td>
            <td>
              <strong>${escapeHtml(item.nome_categoria)}</strong><br>
              <small>${escapeHtml(item.descricao_itens)}</small>
            </td>
            <td>${escapeHtml(item.quantidade_estimada)}${pesoInfo}</td>
            <td><small>${detalhesAtendimento.map(escapeHtml).join('<br>')}</small></td>
            <td><span class="badge badge-${item.status}">${formatarStatus(item.status)}</span></td>
            <td><div class="actions-cell">${acoes.length ? acoes.join('') : '-'}</div></td>
          </tr>
        `;
      })
      .join('');
  } catch (err) {
    exibirFeedback(err.message, 'error');
  }
}

// Funções acionadas pelos botões da tabela
window.abrirModalAgendar = (id) => {
  document.getElementById('agendar-id').value = id;
  document.getElementById('agendar-protocolo').textContent = id;
  const amanha = new Date(Date.now() + 24 * 60 * 60 * 1000);
  const pad = (n) => String(n).padStart(2, '0');
  document.getElementById('agendar-data').value =
    `${amanha.getFullYear()}-${pad(amanha.getMonth() + 1)}-${pad(amanha.getDate())}T09:00`;
  document.getElementById('agendar-obs').value = '';
  abrirModal('modal-agendar');
};

window.abrirModalConcluir = (id) => {
  document.getElementById('concluir-id').value = id;
  document.getElementById('concluir-protocolo').textContent = id;
  document.getElementById('concluir-peso').value = '';
  document.getElementById('concluir-obs').value = '';
  abrirModal('modal-concluir');
};

window.abrirModalAvaliar = (id) => {
  document.getElementById('avaliar-id').value = id;
  document.getElementById('avaliar-protocolo').textContent = id;
  document.getElementById('avaliar-nota').value = '5';
  document.getElementById('avaliar-comentario').value = '';
  abrirModal('modal-avaliar');
};

window.marcarEmRota = async (id) => {
  try {
    const res = await EcoAPI.iniciarRotaSolicitacao(id);
    await renderizarConsultas();
    exibirFeedback(res.mensagem, 'success');
  } catch (err) {
    exibirFeedback(err.message, 'error');
  }
};

window.cancelarSolicitacao = async (id) => {
  try {
    const res = await EcoAPI.cancelarSolicitacao(id);
    await renderizarConsultas();
    exibirFeedback(res.mensagem, 'success');
  } catch (err) {
    exibirFeedback(err.message, 'error');
  }
};

// ------------------------------------------------------------------
// Renderização: Ecopontos (RF06 e RF09)
// ------------------------------------------------------------------
async function renderizarEcopontos() {
  const bairro = document.getElementById('eco-filtro-bairro').value.trim();
  const material = document.getElementById('eco-filtro-material').value.trim();
  const ehGestor = usuarioLogado && usuarioLogado.perfil === 'GESTOR';

  try {
    const { ecopontos } = await EcoAPI.listarEcopontos({
      bairro,
      material,
      todos: ehGestor ? '1' : '',
    });

    const grid = document.getElementById('grid-ecopontos');
    if (!ecopontos || ecopontos.length === 0) {
      grid.innerHTML =
        '<p class="subtitle">Nenhum ecoponto encontrado para os critérios informados.</p>';
      return;
    }

    grid.innerHTML = ecopontos
      .map((eco) => {
        const ativo = Number(eco.ativo) === 1;
        const botoesGestor = ehGestor
          ? `
            <div class="actions-cell" style="margin-top:8px;">
              <button class="btn btn-outline btn-xs" onclick="alternarEcoponto(${eco.id_ecoponto})">
                ${ativo ? 'Desativar' : 'Reativar'}
              </button>
              <button class="btn btn-danger btn-xs" onclick="removerEcoponto(${eco.id_ecoponto})">
                Excluir
              </button>
            </div>`
          : '';

        return `
          <article class="ecoponto-card ${ativo ? '' : 'inativo'}">
            <div class="card-header-flex" style="margin-bottom:0;">
              <strong>${escapeHtml(eco.nome)}</strong>
              <span class="badge ${ativo ? 'badge-ATIVO' : 'badge-INATIVO'}">${ativo ? 'Ativo' : 'Inativo'}</span>
            </div>
            <p><strong>Bairro:</strong> ${escapeHtml(eco.bairro)}</p>
            <p><strong>Endereço:</strong> ${escapeHtml(eco.endereco)}</p>
            <p><strong>Materiais:</strong> ${escapeHtml(eco.materiais_aceitos)}</p>
            <p><strong>Horário:</strong> ${escapeHtml(eco.horario_funcionamento)}</p>
            ${botoesGestor}
          </article>
        `;
      })
      .join('');
  } catch (err) {
    exibirFeedback(err.message, 'error');
  }
}

window.alternarEcoponto = async (id) => {
  try {
    const res = await EcoAPI.alternarStatusEcoponto(id);
    await renderizarEcopontos();
    exibirFeedback(res.mensagem, 'success');
  } catch (err) {
    exibirFeedback(err.message, 'error');
  }
};

window.removerEcoponto = async (id) => {
  try {
    const res = await EcoAPI.excluirEcoponto(id);
    await renderizarEcopontos();
    exibirFeedback(res.mensagem, 'success');
  } catch (err) {
    exibirFeedback(err.message, 'error');
  }
};

// ------------------------------------------------------------------
// Renderização: Relatórios Gerenciais (RF10 / HU05)
// ------------------------------------------------------------------
async function renderizarRelatorios() {
  try {
    const dados = await EcoAPI.obterRelatorios();
    ultimoRelatorio = dados;
    const { resumo, por_bairro, por_categoria } = dados;

    const taxa =
      resumo.total_solicitacoes > 0
        ? Math.round((resumo.coletadas / resumo.total_solicitacoes) * 100)
        : 0;

    document.getElementById('rel-total').textContent = resumo.total_solicitacoes;
    document.getElementById('rel-taxa').textContent = `${taxa}%`;
    document.getElementById('rel-peso').textContent =
      `${Number(resumo.peso_total_kg).toFixed(2).replace('.', ',')} kg`;
    document.getElementById('rel-media').textContent =
      resumo.total_avaliacoes > 0
        ? `${resumo.media_avaliacao} ★ (${resumo.total_avaliacoes})`
        : 'Sem notas';

    renderizarGraficoBarras(
      'rel-grafico-bairros',
      por_bairro.map((b) => ({
        rotulo: b.bairro,
        valor: Number(b.total_solicitacoes) || 0,
        detalhe: `${b.total_solicitacoes} sol. (${Number(b.peso_coletado_kg).toFixed(1).replace('.', ',')} kg)`,
      }))
    );

    renderizarGraficoBarras(
      'rel-grafico-categorias',
      por_categoria.map((c) => ({
        rotulo: c.nome_categoria,
        valor: Number(c.total_solicitacoes) || 0,
        detalhe: `${c.total_solicitacoes} sol. (${c.coletadas} colet.)`,
      }))
    );

    document.getElementById('rel-tabela-bairros').innerHTML = por_bairro
      .map(
        (b) => `
        <tr>
          <td><strong>${escapeHtml(b.bairro)}</strong></td>
          <td>${b.total_solicitacoes}</td>
          <td>${b.coletadas}</td>
          <td>${Number(b.peso_coletado_kg).toFixed(2).replace('.', ',')} kg</td>
        </tr>`
      )
      .join('');

    document.getElementById('rel-tabela-categorias').innerHTML = por_categoria
      .map(
        (c) => `
        <tr>
          <td><strong>${escapeHtml(c.nome_categoria)}</strong></td>
          <td>${c.total_solicitacoes}</td>
          <td>${c.coletadas}</td>
          <td>${Number(c.peso_coletado_kg).toFixed(2).replace('.', ',')} kg</td>
        </tr>`
      )
      .join('');
  } catch (err) {
    exibirFeedback(err.message, 'error');
  }
}

function renderizarGraficoBarras(elementId, itens) {
  const container = document.getElementById(elementId);
  if (!container) return;
  const maximo = Math.max(1, ...itens.map((i) => i.valor));
  container.innerHTML = itens
    .map((item) => {
      const pct = Math.round((item.valor / maximo) * 100);
      return `
        <div class="bar-row">
          <div class="bar-row-label">
            <span><strong>${escapeHtml(item.rotulo)}</strong></span>
            <span>${escapeHtml(item.detalhe)}</span>
          </div>
          <div class="bar-track">
            <div class="bar-fill" style="width:${pct}%"></div>
          </div>
        </div>`;
    })
    .join('');
}

function exportarRelatorioCSV() {
  if (!ultimoRelatorio) {
    exibirFeedback('Carregue os relatórios antes de exportar.', 'error');
    return;
  }

  const linhas = [
    'RELATORIO GERENCIAL ECOBAIRRO - POR BAIRRO',
    'Bairro;Total Solicitacoes;Coletadas;Peso Coletado (kg)',
    ...ultimoRelatorio.por_bairro.map(
      (b) => `"${b.bairro}";${b.total_solicitacoes};${b.coletadas};${Number(b.peso_coletado_kg).toFixed(2)}`
    ),
    '',
    'RELATORIO GERENCIAL ECOBAIRRO - POR CATEGORIA',
    'Categoria;Total Solicitacoes;Coletadas;Peso Coletado (kg)',
    ...ultimoRelatorio.por_categoria.map(
      (c) => `"${c.nome_categoria}";${c.total_solicitacoes};${c.coletadas};${Number(c.peso_coletado_kg).toFixed(2)}`
    ),
  ];

  const blob = new Blob(['\uFEFF' + linhas.join('\n')], { type: 'text/csv;charset=utf-8;' });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = 'relatorio-ecobairro.csv';
  a.click();
  URL.revokeObjectURL(url);
  exibirFeedback('Relatório CSV exportado com sucesso!', 'success');
}

// ------------------------------------------------------------------
// Renderização: Inspeção Real das 6 Tabelas do SQLite
// ------------------------------------------------------------------
async function renderizarInspecaoBanco() {
  try {
    const info = await EcoAPI.inspecionarBanco();
    const t = info.tabelas;

    document.getElementById('db-meta-info').innerHTML =
      `Banco conectado: <code>database/${escapeHtml(info.arquivo_banco)}</code> (${escapeHtml(info.sgbd)}) — ` +
      `<strong>${info.contagens.usuario}</strong> usuários, <strong>${info.contagens.categoria_residuo}</strong> categorias, ` +
      `<strong>${info.contagens.solicitacao_coleta}</strong> solicitações, <strong>${info.contagens.atendimento_coleta}</strong> atendimentos, ` +
      `<strong>${info.contagens.avaliacao}</strong> avaliações e <strong>${info.contagens.ecoponto}</strong> ecopontos.`;

    document.getElementById('db-usuarios').innerHTML = t.usuario
      .map(
        (u) => `
        <tr>
          <td>${u.id_usuario}</td>
          <td>${escapeHtml(u.nome)}</td>
          <td>${escapeHtml(u.cpf_cnpj)}</td>
          <td>${escapeHtml(u.email)}</td>
          <td>${escapeHtml(u.bairro)}</td>
          <td><code>${escapeHtml(u.perfil)}</code></td>
          <td><code>${escapeHtml(u.senha_hash_resumo)}</code></td>
        </tr>`
      )
      .join('');

    document.getElementById('db-categorias').innerHTML = t.categoria_residuo
      .map(
        (c) => `
        <tr>
          <td>${c.id_categoria}</td>
          <td>${escapeHtml(c.nome_categoria)}</td>
          <td>${escapeHtml(c.orientacao_descarte)}</td>
        </tr>`
      )
      .join('');

    document.getElementById('db-solicitacoes').innerHTML = t.solicitacao_coleta
      .map(
        (s) => `
        <tr>
          <td>${s.id_solicitacao}</td>
          <td>${s.id_usuario}</td>
          <td>${s.id_categoria}</td>
          <td>${escapeHtml(s.descricao_itens)}</td>
          <td>${escapeHtml(s.quantidade_estimada)}</td>
          <td>${escapeHtml(s.data_solicitacao)}</td>
          <td><span class="badge badge-${s.status}">${formatarStatus(s.status)}</span></td>
        </tr>`
      )
      .join('');

    document.getElementById('db-atendimentos').innerHTML = t.atendimento_coleta
      .map(
        (a) => `
        <tr>
          <td>${a.id_atendimento}</td>
          <td>${a.id_solicitacao}</td>
          <td>${a.id_coletor}</td>
          <td>${escapeHtml(a.data_agendada)}</td>
          <td>${escapeHtml(a.data_conclusao || '-')}</td>
          <td>${a.peso_coletado_kg !== null ? `${Number(a.peso_coletado_kg).toFixed(2)} kg` : '-'}</td>
          <td>${escapeHtml(a.observacao_coletor || '-')}</td>
        </tr>`
      )
      .join('');

    document.getElementById('db-avaliacoes').innerHTML = t.avaliacao
      .map(
        (av) => `
        <tr>
          <td>${av.id_avaliacao}</td>
          <td>${av.id_solicitacao}</td>
          <td><span class="stars">${'★'.repeat(av.nota)} (${av.nota}/5)</span></td>
          <td>${escapeHtml(av.comentario || '-')}</td>
          <td>${escapeHtml(av.data_avaliacao)}</td>
        </tr>`
      )
      .join('');

    document.getElementById('db-ecopontos').innerHTML = t.ecoponto
      .map(
        (e) => `
        <tr>
          <td>${e.id_ecoponto}</td>
          <td>${escapeHtml(e.nome)}</td>
          <td>${escapeHtml(e.bairro)}</td>
          <td>${escapeHtml(e.materiais_aceitos)}</td>
          <td>${escapeHtml(e.horario_funcionamento)}</td>
          <td><span class="badge ${e.ativo ? 'badge-ATIVO' : 'badge-INATIVO'}">${e.ativo ? '1 (Ativo)' : '0 (Inativo)'}</span></td>
        </tr>`
      )
      .join('');
  } catch (err) {
    exibirFeedback(err.message, 'error');
  }
}

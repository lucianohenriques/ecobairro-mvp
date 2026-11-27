/**
 * Cliente HTTP da API REST do EcoBairro (Python + SQLite 3).
 * Substitui o armazenamento local simulado pela persistência real em banco de dados.
 */

const TOKEN_STORAGE_KEY = 'ecobairro_auth_token';

const EcoAPI = {
  getToken() {
    return sessionStorage.getItem(TOKEN_STORAGE_KEY);
  },

  setToken(token) {
    if (token) {
      sessionStorage.setItem(TOKEN_STORAGE_KEY, token);
    } else {
      sessionStorage.removeItem(TOKEN_STORAGE_KEY);
    }
  },

  async request(path, options = {}) {
    const headers = {
      'Content-Type': 'application/json',
      ...(options.headers || {}),
    };

    const token = this.getToken();
    if (token) {
      headers.Authorization = `Bearer ${token}`;
    }

    let response;
    try {
      response = await fetch(path, {
        ...options,
        headers,
      });
    } catch {
      throw new Error(
        'Não foi possível conectar ao servidor EcoBairro. Execute "python server.py" e acesse http://127.0.0.1:8000.'
      );
    }

    const data = await response.json().catch(() => ({}));
    if (!response.ok) {
      const err = new Error(data.erro || `Erro HTTP ${response.status}`);
      err.status = response.status;
      err.regra = data.regra || null;
      throw err;
    }
    return data;
  },

  // Autenticação e Usuários
  register(payload) {
    return this.request('/api/auth/register', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  },

  login(email, senha) {
    return this.request('/api/auth/login', {
      method: 'POST',
      body: JSON.stringify({ email, senha }),
    });
  },

  logout() {
    return this.request('/api/auth/logout', { method: 'POST' });
  },

  me() {
    return this.request('/api/auth/me');
  },

  // Categorias
  listarCategorias() {
    return this.request('/api/categorias');
  },

  // Solicitações e Atendimentos
  listarSolicitacoes(filtros = {}) {
    const qs = new URLSearchParams();
    Object.entries(filtros).forEach(([k, v]) => {
      if (v !== undefined && v !== null && String(v).trim() !== '') {
        qs.set(k, String(v).trim());
      }
    });
    const suffix = qs.toString() ? `?${qs.toString()}` : '';
    return this.request(`/api/solicitacoes${suffix}`);
  },

  criarSolicitacao(payload) {
    return this.request('/api/solicitacoes', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  },

  agendarSolicitacao(id, payload) {
    return this.request(`/api/solicitacoes/${id}/agendar`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    });
  },

  iniciarRotaSolicitacao(id) {
    return this.request(`/api/solicitacoes/${id}/em-rota`, {
      method: 'PATCH',
    });
  },

  concluirSolicitacao(id, payload) {
    return this.request(`/api/solicitacoes/${id}/concluir`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    });
  },

  cancelarSolicitacao(id) {
    return this.request(`/api/solicitacoes/${id}/cancelar`, {
      method: 'PATCH',
    });
  },

  avaliarSolicitacao(id, payload) {
    return this.request(`/api/solicitacoes/${id}/avaliar`, {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  },

  // Ecopontos
  listarEcopontos(filtros = {}) {
    const qs = new URLSearchParams();
    Object.entries(filtros).forEach(([k, v]) => {
      if (v !== undefined && v !== null && String(v).trim() !== '') {
        qs.set(k, String(v).trim());
      }
    });
    const suffix = qs.toString() ? `?${qs.toString()}` : '';
    return this.request(`/api/ecopontos${suffix}`);
  },

  criarEcoponto(payload) {
    return this.request('/api/ecopontos', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  },

  alternarStatusEcoponto(id) {
    return this.request(`/api/ecopontos/${id}/status`, {
      method: 'PATCH',
    });
  },

  excluirEcoponto(id) {
    return this.request(`/api/ecopontos/${id}`, {
      method: 'DELETE',
    });
  },

  // Relatórios e Inspeção SQL
  obterRelatorios() {
    return this.request('/api/relatorios');
  },

  inspecionarBanco() {
    return this.request('/api/db/inspecao');
  },

  resetarBanco() {
    return this.request('/api/db/reset', { method: 'POST' });
  },
};

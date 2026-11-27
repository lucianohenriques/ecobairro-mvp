"""
Servidor HTTP + API REST do MVP EcoBairro.
Arquitetura em camadas (Unidade III):
  Usuário -> Interface Web (HTML/CSS/JS) -> API REST (Python) -> Banco SQLite

Execução:
  python server.py
  python server.py --port 8000
  python server.py --init-db
"""

from __future__ import annotations

import argparse
import json
import mimetypes
import os
import re
import secrets
import sqlite3
from datetime import datetime
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from backend.db import (
    BASE_DIR,
    DB_PATH,
    gerar_hash_senha,
    get_connection,
    init_db,
    inspecionar_tabelas,
    serializar_usuario,
    verificar_senha,
)

# Sessões em memória: token -> id_usuario
SESSOES_ATIVAS: dict[str, int] = {}

EMAIL_REGEX = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
PERFIS_VALIDOS = {"MORADOR", "COLETOR", "GESTOR"}
STATUS_VALIDOS = {"PENDENTE", "AGENDADA", "EM_ROTA", "COLETADA", "CANCELADA"}

# Diretórios públicos permitidos para arquivos estáticos
PUBLIC_STATIC_PREFIXES = ("css/", "js/", "assets/")
PUBLIC_ROOT_FILES = {"index.html"}


def limpar_digitos(valor: str) -> str:
    return re.sub(r"\D", "", valor or "")


def validar_cpf_cnpj(valor: str) -> bool:
    digitos = limpar_digitos(valor)
    return len(digitos) in (11, 14)


def agora_sql() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


class EcoBairroHandler(BaseHTTPRequestHandler):
    """Manipulador HTTP para arquivos estáticos e rotas REST /api/*."""

    db_path: Path = DB_PATH

    def log_message(self, format: str, *args) -> None:
        hora = datetime.now().strftime("%H:%M:%S")
        print(f"[{hora}] {self.address_string()} - {format % args}")

    # ------------------------------------------------------------------
    # Utilitários HTTP / JSON / Autenticação
    # ------------------------------------------------------------------
    def _send_json(self, payload: dict | list, status: int = HTTPStatus.OK) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _send_error_json(self, mensagem: str, status: int = HTTPStatus.BAD_REQUEST, codigo_rn: str | None = None) -> None:
        payload = {"erro": mensagem}
        if codigo_rn:
            payload["regra"] = codigo_rn
        self._send_json(payload, status=status)

    def _read_json_body(self) -> dict | None:
        length = int(self.headers.get("Content-Length", "0") or 0)
        if length == 0:
            return {}
        try:
            raw = self.rfile.read(length).decode("utf-8")
            data = json.loads(raw)
            return data if isinstance(data, dict) else None
        except (UnicodeDecodeError, json.JSONDecodeError):
            return None

    def _get_token(self) -> str | None:
        auth = self.headers.get("Authorization", "")
        if auth.startswith("Bearer "):
            return auth[7:].strip()
        return None

    def _get_usuario_autenticado(self) -> sqlite3.Row | None:
        token = self._get_token()
        if not token or token not in SESSOES_ATIVAS:
            return None
        user_id = SESSOES_ATIVAS[token]
        with get_connection(self.db_path) as conn:
            return conn.execute(
                "SELECT * FROM usuario WHERE id_usuario = ?", (user_id,)
            ).fetchone()

    def _exigir_autenticacao(self) -> sqlite3.Row | None:
        user = self._get_usuario_autenticado()
        if not user:
            self._send_error_json(
                "Acesso negado (RN04): é necessário estar autenticado para acessar este recurso.",
                status=HTTPStatus.UNAUTHORIZED,
                codigo_rn="RN04",
            )
            return None
        return user

    # ------------------------------------------------------------------
    # Roteamento por verbo HTTP
    # ------------------------------------------------------------------
    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path
        params = parse_qs(parsed.query)

        if path == "/api/health":
            return self._handle_health()
        if path == "/api/auth/me":
            return self._handle_me()
        if path == "/api/categorias":
            return self._handle_listar_categorias()
        if path == "/api/ecopontos":
            return self._handle_listar_ecopontos(params)
        if path == "/api/solicitacoes":
            return self._handle_listar_solicitacoes(params)
        if path == "/api/relatorios":
            return self._handle_relatorios()
        if path == "/api/db/inspecao":
            return self._handle_db_inspecao()
        if path.startswith("/api/"):
            return self._send_error_json("Endpoint da API não encontrado.", HTTPStatus.NOT_FOUND)

        return self._serve_static(path)

    def do_POST(self) -> None:
        path = urlparse(self.path).path

        if path == "/api/auth/register":
            return self._handle_register()
        if path == "/api/auth/login":
            return self._handle_login()
        if path == "/api/auth/logout":
            return self._handle_logout()
        if path == "/api/solicitacoes":
            return self._handle_criar_solicitacao()
        if path == "/api/ecopontos":
            return self._handle_criar_ecoponto()
        if path == "/api/db/reset":
            return self._handle_db_reset()

        match_avaliar = re.fullmatch(r"/api/solicitacoes/(\d+)/avaliar", path)
        if match_avaliar:
            return self._handle_avaliar_solicitacao(int(match_avaliar.group(1)))

        return self._send_error_json("Endpoint POST não encontrado.", HTTPStatus.NOT_FOUND)

    def do_PATCH(self) -> None:
        path = urlparse(self.path).path

        match_agendar = re.fullmatch(r"/api/solicitacoes/(\d+)/agendar", path)
        if match_agendar:
            return self._handle_agendar_solicitacao(int(match_agendar.group(1)))

        match_rota = re.fullmatch(r"/api/solicitacoes/(\d+)/em-rota", path)
        if match_rota:
            return self._handle_em_rota_solicitacao(int(match_rota.group(1)))

        match_concluir = re.fullmatch(r"/api/solicitacoes/(\d+)/concluir", path)
        if match_concluir:
            return self._handle_concluir_solicitacao(int(match_concluir.group(1)))

        match_cancelar = re.fullmatch(r"/api/solicitacoes/(\d+)/cancelar", path)
        if match_cancelar:
            return self._handle_cancelar_solicitacao(int(match_cancelar.group(1)))

        match_eco_status = re.fullmatch(r"/api/ecopontos/(\d+)/status", path)
        if match_eco_status:
            return self._handle_toggle_ecoponto(int(match_eco_status.group(1)))

        return self._send_error_json("Endpoint PATCH não encontrado.", HTTPStatus.NOT_FOUND)

    def do_DELETE(self) -> None:
        path = urlparse(self.path).path

        match_eco = re.fullmatch(r"/api/ecopontos/(\d+)", path)
        if match_eco:
            return self._handle_excluir_ecoponto(int(match_eco.group(1)))

        return self._send_error_json("Endpoint DELETE não encontrado.", HTTPStatus.NOT_FOUND)

    # ------------------------------------------------------------------
    # Arquivos Estáticos (Front-End)
    # ------------------------------------------------------------------
    def _serve_static(self, raw_path: str) -> None:
        rel = "index.html" if raw_path in ("", "/") else raw_path.lstrip("/")
        if rel not in PUBLIC_ROOT_FILES and not rel.startswith(PUBLIC_STATIC_PREFIXES):
            self.send_error(HTTPStatus.NOT_FOUND, "Arquivo não encontrado")
            return

        file_path = (BASE_DIR / rel).resolve()
        try:
            file_path.relative_to(BASE_DIR.resolve())
        except ValueError:
            self.send_error(HTTPStatus.FORBIDDEN, "Acesso negado")
            return

        if not file_path.is_file():
            self.send_error(HTTPStatus.NOT_FOUND, "Arquivo não encontrado")
            return

        mime, _ = mimetypes.guess_type(str(file_path))
        content = file_path.read_bytes()
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", f"{mime or 'application/octet-stream'}; charset=utf-8")
        self.send_header("Content-Length", str(len(content)))
        self.end_headers()
        self.wfile.write(content)

    # ------------------------------------------------------------------
    # Endpoints de Saúde e Autenticação (Algoritmo 1 / RF01 / RF02)
    # ------------------------------------------------------------------
    def _handle_health(self) -> None:
        with get_connection(self.db_path) as conn:
            total_sol = conn.execute("SELECT COUNT(*) FROM solicitacao_coleta").fetchone()[0]
        self._send_json(
            {
                "status": "ok",
                "aplicacao": "EcoBairro v1.0 Final",
                "versao": "1.0.0",
                "banco": str(self.db_path.name),
                "sqlite_versao": sqlite3.sqlite_version,
                "solicitacoes_registradas": total_sol,
            }
        )

    def _handle_me(self) -> None:
        user = self._exigir_autenticacao()
        if not user:
            return
        self._send_json({"usuario": serializar_usuario(user)})

    def _handle_register(self) -> None:
        """Algoritmo 1 (CadastrarUsuario) — Atividade Prática 2."""
        body = self._read_json_body()
        if body is None:
            return self._send_error_json("Corpo JSON inválido.")

        nome = (body.get("nome") or "").strip()
        cpf_cnpj = (body.get("cpf_cnpj") or "").strip()
        email = (body.get("email") or "").strip().lower()
        telefone = (body.get("telefone") or "").strip()
        bairro = (body.get("bairro") or "").strip()
        endereco = (body.get("endereco") or "").strip()
        perfil = (body.get("perfil") or "MORADOR").strip().upper()
        senha = body.get("senha") or ""

        # RN02: Campos obrigatórios
        if not all([nome, cpf_cnpj, email, telefone, bairro, endereco, senha.strip()]):
            return self._send_error_json(
                "Erro (RN02): Todos os campos obrigatórios devem ser preenchidos.",
                codigo_rn="RN02",
            )
        if not EMAIL_REGEX.match(email):
            return self._send_error_json(
                "Erro (RN02): Formato de e-mail inválido.",
                codigo_rn="RN02",
            )
        if not validar_cpf_cnpj(cpf_cnpj):
            return self._send_error_json(
                "Erro (RN02): Informe um CPF (11 dígitos) ou CNPJ (14 dígitos) válido.",
                codigo_rn="RN02",
            )
        if len(senha) < 6:
            return self._send_error_json(
                "Erro (RN02): A senha deve conter no mínimo 6 caracteres.",
                codigo_rn="RN02",
            )
        if perfil not in PERFIS_VALIDOS:
            return self._send_error_json(
                "Erro (RN02): Perfil inválido. Utilize MORADOR, COLETOR ou GESTOR.",
                codigo_rn="RN02",
            )

        with get_connection(self.db_path) as conn:
            # RN01: Não permitir e-mail ou CPF/CNPJ duplicado
            duplicado = conn.execute(
                """
                SELECT email, cpf_cnpj FROM usuario
                WHERE LOWER(email) = ? OR cpf_cnpj = ?
                """,
                (email, cpf_cnpj),
            ).fetchone()
            if duplicado:
                return self._send_error_json(
                    "Erro (RN01): Já existe um usuário cadastrado com este e-mail ou CPF/CNPJ.",
                    status=HTTPStatus.CONFLICT,
                    codigo_rn="RN01",
                )

            senha_hash = gerar_hash_senha(senha)
            cursor = conn.execute(
                """
                INSERT INTO usuario
                    (nome, cpf_cnpj, email, telefone, bairro, endereco, perfil, senha_hash)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (nome, cpf_cnpj, email, telefone, bairro, endereco, perfil, senha_hash),
            )
            conn.commit()
            novo = conn.execute(
                "SELECT * FROM usuario WHERE id_usuario = ?", (cursor.lastrowid,)
            ).fetchone()

        token = secrets.token_urlsafe(32)
        SESSOES_ATIVAS[token] = novo["id_usuario"]

        self._send_json(
            {
                "mensagem": f"Cadastro realizado com sucesso! Bem-vindo(a), {novo['nome']}.",
                "token": token,
                "usuario": serializar_usuario(novo),
            },
            status=HTTPStatus.CREATED,
        )

    def _handle_login(self) -> None:
        """RF02 + RN03: Validação de acesso por e-mail e senha com hash."""
        body = self._read_json_body()
        if body is None:
            return self._send_error_json("Corpo JSON inválido.")

        email = (body.get("email") or "").strip().lower()
        senha = body.get("senha") or ""

        if not email or not senha.strip():
            return self._send_error_json(
                "Erro (RN02): Informe e-mail e senha para entrar.",
                codigo_rn="RN02",
            )

        with get_connection(self.db_path) as conn:
            user = conn.execute(
                "SELECT * FROM usuario WHERE LOWER(email) = ?", (email,)
            ).fetchone()

        if not user or not verificar_senha(senha, user["senha_hash"]):
            return self._send_error_json(
                "Erro (RN03): E-mail ou senha inválidos.",
                status=HTTPStatus.UNAUTHORIZED,
                codigo_rn="RN03",
            )

        token = secrets.token_urlsafe(32)
        SESSOES_ATIVAS[token] = user["id_usuario"]

        self._send_json(
            {
                "mensagem": f"Autenticado com sucesso como {user['nome']}.",
                "token": token,
                "usuario": serializar_usuario(user),
            }
        )

    def _handle_logout(self) -> None:
        token = self._get_token()
        if token and token in SESSOES_ATIVAS:
            del SESSOES_ATIVAS[token]
        self._send_json({"mensagem": "Sessão encerrada com sucesso."})

    # ------------------------------------------------------------------
    # Categorias de Resíduo
    # ------------------------------------------------------------------
    def _handle_listar_categorias(self) -> None:
        with get_connection(self.db_path) as conn:
            rows = conn.execute(
                "SELECT * FROM categoria_residuo ORDER BY id_categoria"
            ).fetchall()
        self._send_json({"categorias": [dict(r) for r in rows]})

    # ------------------------------------------------------------------
    # Solicitações de Coleta (Algoritmos 2, 3 e 4 / RF03, RF04, RF05, RF08)
    # ------------------------------------------------------------------
    def _handle_listar_solicitacoes(self, params: dict[str, list[str]]) -> None:
        user = self._exigir_autenticacao()
        if not user:
            return

        status_filtro = (params.get("status", [""])[0] or "").strip().upper()
        categoria_filtro = (params.get("categoria", [""])[0] or "").strip()
        bairro_filtro = (params.get("bairro", [""])[0] or "").strip().lower()
        busca = (params.get("busca", [""])[0] or "").strip().lower()
        modo = (params.get("modo", [""])[0] or "").strip().lower()

        sql = """
            SELECT
                s.id_solicitacao,
                s.id_usuario,
                s.id_categoria,
                s.descricao_itens,
                s.quantidade_estimada,
                s.endereco_coleta,
                s.data_solicitacao,
                s.status,
                u.nome AS nome_morador,
                u.telefone AS telefone_morador,
                u.bairro AS bairro_morador,
                c.nome_categoria,
                c.orientacao_descarte,
                a.id_atendimento,
                a.id_coletor,
                uc.nome AS nome_coletor,
                a.data_agendada,
                a.data_conclusao,
                a.peso_coletado_kg,
                a.observacao_coletor,
                av.id_avaliacao,
                av.nota AS avaliacao_nota,
                av.comentario AS avaliacao_comentario,
                av.data_avaliacao
            FROM solicitacao_coleta s
            INNER JOIN usuario u ON u.id_usuario = s.id_usuario
            INNER JOIN categoria_residuo c ON c.id_categoria = s.id_categoria
            LEFT JOIN atendimento_coleta a ON a.id_solicitacao = s.id_solicitacao
            LEFT JOIN usuario uc ON uc.id_usuario = a.id_coletor
            LEFT JOIN avaliacao av ON av.id_solicitacao = s.id_solicitacao
            WHERE 1 = 1
        """
        args: list = []

        # Morador visualiza apenas seu próprio histórico (RF04 / Algoritmo 4)
        if user["perfil"] == "MORADOR":
            sql += " AND s.id_usuario = ?"
            args.append(user["id_usuario"])

        # Modo Fila FIFO (Algoritmo 3): apenas ativas, mais antigas primeiro
        if modo == "fila":
            if status_filtro in ("PENDENTE", "AGENDADA", "EM_ROTA"):
                sql += " AND s.status = ?"
                args.append(status_filtro)
            else:
                sql += " AND s.status IN ('PENDENTE', 'AGENDADA', 'EM_ROTA')"
        elif status_filtro in STATUS_VALIDOS:
            sql += " AND s.status = ?"
            args.append(status_filtro)

        if categoria_filtro.isdigit():
            sql += " AND s.id_categoria = ?"
            args.append(int(categoria_filtro))

        if bairro_filtro:
            sql += " AND LOWER(u.bairro) LIKE ?"
            args.append(f"%{bairro_filtro}%")

        if busca:
            sql += """
                AND (
                    CAST(s.id_solicitacao AS TEXT) LIKE ?
                    OR LOWER(s.descricao_itens) LIKE ?
                    OR LOWER(u.nome) LIKE ?
                    OR LOWER(u.bairro) LIKE ?
                    OR LOWER(c.nome_categoria) LIKE ?
                )
            """
            like = f"%{busca}%"
            args.extend([like, like, like, like, like])

        if modo == "fila":
            # FIFO (First In, First Out): solicitações mais antigas primeiro!
            sql += " ORDER BY s.data_solicitacao ASC, s.id_solicitacao ASC"
        else:
            sql += " ORDER BY s.id_solicitacao DESC"

        with get_connection(self.db_path) as conn:
            rows = conn.execute(sql, args).fetchall()
            bairros = [
                r["bairro"]
                for r in conn.execute(
                    "SELECT DISTINCT bairro FROM usuario ORDER BY bairro"
                ).fetchall()
            ]

        self._send_json(
            {
                "solicitacoes": [dict(r) for r in rows],
                "bairros_disponiveis": bairros,
            }
        )

    def _handle_criar_solicitacao(self) -> None:
        """Algoritmo 2 (RegistrarSolicitacaoColeta) — Atividade Prática 2."""
        user = self._exigir_autenticacao()
        if not user:
            return

        body = self._read_json_body()
        if body is None:
            return self._send_error_json("Corpo JSON inválido.")

        id_categoria = body.get("id_categoria")
        descricao_itens = (body.get("descricao_itens") or "").strip()
        quantidade_estimada = (body.get("quantidade_estimada") or "").strip()
        endereco_coleta = (body.get("endereco_coleta") or "").strip()

        if not id_categoria or not descricao_itens or not quantidade_estimada or not endereco_coleta:
            return self._send_error_json(
                "Erro (RN02): Informe categoria, descrição dos itens, quantidade estimada e endereço de retirada.",
                codigo_rn="RN02",
            )

        try:
            id_categoria_int = int(id_categoria)
        except (TypeError, ValueError):
            return self._send_error_json("Categoria inválida.", codigo_rn="RN02")

        with get_connection(self.db_path) as conn:
            cat = conn.execute(
                "SELECT id_categoria FROM categoria_residuo WHERE id_categoria = ?",
                (id_categoria_int,),
            ).fetchone()
            if not cat:
                return self._send_error_json("Categoria de resíduo não encontrada.", HTTPStatus.NOT_FOUND)

            cursor = conn.execute(
                """
                INSERT INTO solicitacao_coleta
                    (id_usuario, id_categoria, descricao_itens, quantidade_estimada, endereco_coleta, data_solicitacao, status)
                VALUES (?, ?, ?, ?, ?, ?, 'PENDENTE')
                """,
                (
                    user["id_usuario"],
                    id_categoria_int,
                    descricao_itens,
                    quantidade_estimada,
                    endereco_coleta,
                    agora_sql(),
                ),
            )
            conn.commit()
            criada = conn.execute(
                "SELECT * FROM solicitacao_coleta WHERE id_solicitacao = ?",
                (cursor.lastrowid,),
            ).fetchone()

        self._send_json(
            {
                "mensagem": f"Solicitação registrada com sucesso! Protocolo #{criada['id_solicitacao']} (Status: PENDENTE).",
                "solicitacao": dict(criada),
            },
            status=HTTPStatus.CREATED,
        )

    def _handle_agendar_solicitacao(self, id_solicitacao: int) -> None:
        """Algoritmo 3 (Agendar na Fila FIFO) — grava em atendimento_coleta."""
        user = self._exigir_autenticacao()
        if not user:
            return
        if user["perfil"] not in ("COLETOR", "GESTOR"):
            return self._send_error_json(
                "Acesso negado (RN06): Apenas COLETOR ou GESTOR podem agendar coletas.",
                status=HTTPStatus.FORBIDDEN,
                codigo_rn="RN06",
            )

        body = self._read_json_body()
        if body is None:
            return self._send_error_json("Corpo JSON inválido.")

        data_agendada = (body.get("data_agendada") or "").strip()
        observacao = (body.get("observacao_coletor") or "").strip()

        if not data_agendada:
            return self._send_error_json(
                "Erro (RN02): Informe a data e horário previstos para o agendamento.",
                codigo_rn="RN02",
            )

        data_agendada_sql = data_agendada.replace("T", " ")
        if len(data_agendada_sql) == 16:
            data_agendada_sql += ":00"

        with get_connection(self.db_path) as conn:
            sol = conn.execute(
                "SELECT * FROM solicitacao_coleta WHERE id_solicitacao = ?",
                (id_solicitacao,),
            ).fetchone()
            if not sol:
                return self._send_error_json("Solicitação não encontrada.", HTTPStatus.NOT_FOUND)
            if sol["status"] != "PENDENTE":
                return self._send_error_json(
                    f"Transição inválida (RN05): Somente solicitações PENDENTES podem ser agendadas (status atual: {sol['status']}).",
                    codigo_rn="RN05",
                )

            conn.execute(
                "UPDATE solicitacao_coleta SET status = 'AGENDADA' WHERE id_solicitacao = ?",
                (id_solicitacao,),
            )
            conn.execute(
                """
                INSERT INTO atendimento_coleta
                    (id_solicitacao, id_coletor, data_agendada, observacao_coletor)
                VALUES (?, ?, ?, ?)
                """,
                (id_solicitacao, user["id_usuario"], data_agendada_sql, observacao or None),
            )
            conn.commit()

        self._send_json(
            {
                "mensagem": f"Protocolo #{id_solicitacao} agendado para {data_agendada_sql}! Morador notificado no painel.",
                "status": "AGENDADA",
            }
        )

    def _handle_em_rota_solicitacao(self, id_solicitacao: int) -> None:
        """Atualiza status AGENDADA -> EM_ROTA (RF05 / RN05 / RN06)."""
        user = self._exigir_autenticacao()
        if not user:
            return
        if user["perfil"] not in ("COLETOR", "GESTOR"):
            return self._send_error_json(
                "Acesso negado (RN06): Apenas COLETOR ou GESTOR podem iniciar rota.",
                status=HTTPStatus.FORBIDDEN,
                codigo_rn="RN06",
            )

        with get_connection(self.db_path) as conn:
            sol = conn.execute(
                "SELECT status FROM solicitacao_coleta WHERE id_solicitacao = ?",
                (id_solicitacao,),
            ).fetchone()
            if not sol:
                return self._send_error_json("Solicitação não encontrada.", HTTPStatus.NOT_FOUND)
            if sol["status"] != "AGENDADA":
                return self._send_error_json(
                    f"Transição inválida (RN05): Apenas solicitações AGENDADAS podem entrar EM_ROTA (atual: {sol['status']}).",
                    codigo_rn="RN05",
                )
            conn.execute(
                "UPDATE solicitacao_coleta SET status = 'EM_ROTA' WHERE id_solicitacao = ?",
                (id_solicitacao,),
            )
            conn.commit()

        self._send_json(
            {
                "mensagem": f"Protocolo #{id_solicitacao} atualizado para EM_ROTA! Morador notificado.",
                "status": "EM_ROTA",
            }
        )

    def _handle_concluir_solicitacao(self, id_solicitacao: int) -> None:
        """Algoritmo 3 (Concluir Coleta) — grava peso real e data_conclusao em atendimento_coleta."""
        user = self._exigir_autenticacao()
        if not user:
            return
        if user["perfil"] not in ("COLETOR", "GESTOR"):
            return self._send_error_json(
                "Acesso negado (RN06): Apenas COLETOR ou GESTOR podem concluir coletas.",
                status=HTTPStatus.FORBIDDEN,
                codigo_rn="RN06",
            )

        body = self._read_json_body()
        if body is None:
            return self._send_error_json("Corpo JSON inválido.")

        try:
            peso_kg = float(body.get("peso_coletado_kg"))
        except (TypeError, ValueError):
            return self._send_error_json(
                "Erro (RN07): Informe um peso coletado numérico válido (maior que zero).",
                codigo_rn="RN07",
            )

        if peso_kg <= 0:
            return self._send_error_json(
                "Erro (RN07): O peso coletado não pode ser zero ou negativo.",
                codigo_rn="RN07",
            )

        observacao = (body.get("observacao_coletor") or "").strip()

        with get_connection(self.db_path) as conn:
            sol = conn.execute(
                "SELECT status FROM solicitacao_coleta WHERE id_solicitacao = ?",
                (id_solicitacao,),
            ).fetchone()
            if not sol:
                return self._send_error_json("Solicitação não encontrada.", HTTPStatus.NOT_FOUND)
            if sol["status"] not in ("AGENDADA", "EM_ROTA"):
                return self._send_error_json(
                    f"Transição inválida (RN05): Somente solicitações AGENDADAS ou EM_ROTA podem ser concluídas (atual: {sol['status']}).",
                    codigo_rn="RN05",
                )

            agora = agora_sql()
            conn.execute(
                "UPDATE solicitacao_coleta SET status = 'COLETADA' WHERE id_solicitacao = ?",
                (id_solicitacao,),
            )
            atendimento = conn.execute(
                "SELECT id_atendimento FROM atendimento_coleta WHERE id_solicitacao = ?",
                (id_solicitacao,),
            ).fetchone()
            if atendimento:
                conn.execute(
                    """
                    UPDATE atendimento_coleta
                    SET data_conclusao = ?, peso_coletado_kg = ?,
                        observacao_coletor = COALESCE(NULLIF(?, ''), observacao_coletor)
                    WHERE id_solicitacao = ?
                    """,
                    (agora, round(peso_kg, 2), observacao, id_solicitacao),
                )
            else:
                conn.execute(
                    """
                    INSERT INTO atendimento_coleta
                        (id_solicitacao, id_coletor, data_agendada, data_conclusao, peso_coletado_kg, observacao_coletor)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (id_solicitacao, user["id_usuario"], agora, agora, round(peso_kg, 2), observacao or None),
                )
            conn.commit()

        self._send_json(
            {
                "mensagem": f"Coleta do protocolo #{id_solicitacao} concluída ({peso_kg:.2f} kg registrados)!",
                "status": "COLETADA",
            }
        )

    def _handle_cancelar_solicitacao(self, id_solicitacao: int) -> None:
        """Cancela solicitação respeitando perfil e estado (RN05 / RN06)."""
        user = self._exigir_autenticacao()
        if not user:
            return

        with get_connection(self.db_path) as conn:
            sol = conn.execute(
                "SELECT id_usuario, status FROM solicitacao_coleta WHERE id_solicitacao = ?",
                (id_solicitacao,),
            ).fetchone()
            if not sol:
                return self._send_error_json("Solicitação não encontrada.", HTTPStatus.NOT_FOUND)

            if user["perfil"] == "MORADOR":
                if sol["id_usuario"] != user["id_usuario"]:
                    return self._send_error_json(
                        "Acesso negado (RN06): Você só pode cancelar suas próprias solicitações.",
                        status=HTTPStatus.FORBIDDEN,
                        codigo_rn="RN06",
                    )
                if sol["status"] != "PENDENTE":
                    return self._send_error_json(
                        "Transição inválida (RN05): O morador só pode cancelar solicitações ainda PENDENTES.",
                        codigo_rn="RN05",
                    )
            else:
                if sol["status"] in ("COLETADA", "CANCELADA"):
                    return self._send_error_json(
                        f"Transição inválida (RN05): Não é possível cancelar uma solicitação já {sol['status']}.",
                        codigo_rn="RN05",
                    )

            conn.execute(
                "UPDATE solicitacao_coleta SET status = 'CANCELADA' WHERE id_solicitacao = ?",
                (id_solicitacao,),
            )
            conn.commit()

        self._send_json(
            {
                "mensagem": f"Solicitação #{id_solicitacao} cancelada com sucesso.",
                "status": "CANCELADA",
            }
        )

    def _handle_avaliar_solicitacao(self, id_solicitacao: int) -> None:
        """Registra avaliação (nota 1..5 e comentário) na tabela AVALIACAO (RN08)."""
        user = self._exigir_autenticacao()
        if not user:
            return

        body = self._read_json_body()
        if body is None:
            return self._send_error_json("Corpo JSON inválido.")

        try:
            nota = int(body.get("nota"))
        except (TypeError, ValueError):
            return self._send_error_json(
                "Erro (RN08): Informe uma nota inteira de 1 a 5.",
                codigo_rn="RN08",
            )
        if nota < 1 or nota > 5:
            return self._send_error_json(
                "Erro (RN08): A nota de avaliação deve estar entre 1 e 5.",
                codigo_rn="RN08",
            )

        comentario = (body.get("comentario") or "").strip()[:300]

        with get_connection(self.db_path) as conn:
            sol = conn.execute(
                "SELECT id_usuario, status FROM solicitacao_coleta WHERE id_solicitacao = ?",
                (id_solicitacao,),
            ).fetchone()
            if not sol:
                return self._send_error_json("Solicitação não encontrada.", HTTPStatus.NOT_FOUND)
            if sol["id_usuario"] != user["id_usuario"]:
                return self._send_error_json(
                    "Acesso negado (RN06): Apenas o morador solicitante pode avaliar o atendimento.",
                    status=HTTPStatus.FORBIDDEN,
                    codigo_rn="RN06",
                )
            if sol["status"] != "COLETADA":
                return self._send_error_json(
                    "Erro (RN08): Somente solicitações com status COLETADA podem ser avaliadas.",
                    codigo_rn="RN08",
                )
            ja_avaliada = conn.execute(
                "SELECT id_avaliacao FROM avaliacao WHERE id_solicitacao = ?",
                (id_solicitacao,),
            ).fetchone()
            if ja_avaliada:
                return self._send_error_json(
                    "Erro (RN08): Esta solicitação já foi avaliada anteriormente.",
                    status=HTTPStatus.CONFLICT,
                    codigo_rn="RN08",
                )

            conn.execute(
                """
                INSERT INTO avaliacao (id_solicitacao, nota, comentario, data_avaliacao)
                VALUES (?, ?, ?, ?)
                """,
                (id_solicitacao, nota, comentario or None, agora_sql()),
            )
            conn.commit()

        self._send_json(
            {
                "mensagem": f"Avaliação ({nota}/5 ★) registrada para o protocolo #{id_solicitacao}. Obrigado pelo feedback!",
            },
            status=HTTPStatus.CREATED,
        )

    # ------------------------------------------------------------------
    # Ecopontos (RF06 Consulta pública e RF09 Gestão pelo Gestor)
    # ------------------------------------------------------------------
    def _handle_listar_ecopontos(self, params: dict[str, list[str]]) -> None:
        bairro = (params.get("bairro", [""])[0] or "").strip().lower()
        material = (params.get("material", [""])[0] or "").strip().lower()
        incluir_inativos = (params.get("todos", [""])[0] or "").strip() == "1"

        sql = "SELECT * FROM ecoponto WHERE 1 = 1"
        args: list = []

        if not incluir_inativos:
            sql += " AND ativo = 1"
        if bairro:
            sql += " AND LOWER(bairro) LIKE ?"
            args.append(f"%{bairro}%")
        if material:
            sql += " AND LOWER(materiais_aceitos) LIKE ?"
            args.append(f"%{material}%")

        sql += " ORDER BY ativo DESC, bairro ASC, nome ASC"

        with get_connection(self.db_path) as conn:
            rows = conn.execute(sql, args).fetchall()
        self._send_json({"ecopontos": [dict(r) for r in rows]})

    def _handle_criar_ecoponto(self) -> None:
        user = self._exigir_autenticacao()
        if not user:
            return
        if user["perfil"] != "GESTOR":
            return self._send_error_json(
                "Acesso negado (RN06): Apenas usuários com perfil GESTOR podem cadastrar ecopontos.",
                status=HTTPStatus.FORBIDDEN,
                codigo_rn="RN06",
            )

        body = self._read_json_body()
        if body is None:
            return self._send_error_json("Corpo JSON inválido.")

        nome = (body.get("nome") or "").strip()
        bairro = (body.get("bairro") or "").strip()
        endereco = (body.get("endereco") or "").strip()
        materiais = (body.get("materiais_aceitos") or "").strip()
        horario = (body.get("horario_funcionamento") or "").strip()

        if not all([nome, bairro, endereco, materiais, horario]):
            return self._send_error_json(
                "Erro (RN02): Preencha todos os campos do ecoponto.",
                codigo_rn="RN02",
            )

        with get_connection(self.db_path) as conn:
            cursor = conn.execute(
                """
                INSERT INTO ecoponto (nome, bairro, endereco, materiais_aceitos, horario_funcionamento, ativo)
                VALUES (?, ?, ?, ?, ?, 1)
                """,
                (nome, bairro, endereco, materiais, horario),
            )
            conn.commit()
            novo = conn.execute(
                "SELECT * FROM ecoponto WHERE id_ecoponto = ?", (cursor.lastrowid,)
            ).fetchone()

        self._send_json(
            {
                "mensagem": f"Ecoponto '{nome}' cadastrado com sucesso!",
                "ecoponto": dict(novo),
            },
            status=HTTPStatus.CREATED,
        )

    def _handle_toggle_ecoponto(self, id_ecoponto: int) -> None:
        user = self._exigir_autenticacao()
        if not user:
            return
        if user["perfil"] != "GESTOR":
            return self._send_error_json(
                "Acesso negado (RN06): Apenas GESTOR pode alterar o status de ecopontos.",
                status=HTTPStatus.FORBIDDEN,
                codigo_rn="RN06",
            )

        with get_connection(self.db_path) as conn:
            eco = conn.execute(
                "SELECT id_ecoponto, nome, ativo FROM ecoponto WHERE id_ecoponto = ?",
                (id_ecoponto,),
            ).fetchone()
            if not eco:
                return self._send_error_json("Ecoponto não encontrado.", HTTPStatus.NOT_FOUND)

            novo_ativo = 0 if eco["ativo"] == 1 else 1
            conn.execute(
                "UPDATE ecoponto SET ativo = ? WHERE id_ecoponto = ?",
                (novo_ativo, id_ecoponto),
            )
            conn.commit()

        situacao = "ativado" if novo_ativo == 1 else "desativado"
        self._send_json({"mensagem": f"Ecoponto '{eco['nome']}' {situacao} com sucesso.", "ativo": novo_ativo})

    def _handle_excluir_ecoponto(self, id_ecoponto: int) -> None:
        user = self._exigir_autenticacao()
        if not user:
            return
        if user["perfil"] != "GESTOR":
            return self._send_error_json(
                "Acesso negado (RN06): Apenas GESTOR pode excluir ecopontos.",
                status=HTTPStatus.FORBIDDEN,
                codigo_rn="RN06",
            )

        with get_connection(self.db_path) as conn:
            eco = conn.execute(
                "SELECT nome FROM ecoponto WHERE id_ecoponto = ?", (id_ecoponto,)
            ).fetchone()
            if not eco:
                return self._send_error_json("Ecoponto não encontrado.", HTTPStatus.NOT_FOUND)
            conn.execute("DELETE FROM ecoponto WHERE id_ecoponto = ?", (id_ecoponto,))
            conn.commit()

        self._send_json({"mensagem": f"Ecoponto '{eco['nome']}' removido do banco de dados."})

    # ------------------------------------------------------------------
    # Relatórios Gerenciais (RF10 / HU05)
    # ------------------------------------------------------------------
    def _handle_relatorios(self) -> None:
        user = self._exigir_autenticacao()
        if not user:
            return

        with get_connection(self.db_path) as conn:
            resumo = dict(
                conn.execute(
                    """
                    SELECT
                        COUNT(*) AS total_solicitacoes,
                        SUM(CASE WHEN status = 'PENDENTE' THEN 1 ELSE 0 END) AS pendentes,
                        SUM(CASE WHEN status = 'AGENDADA' THEN 1 ELSE 0 END) AS agendadas,
                        SUM(CASE WHEN status = 'EM_ROTA' THEN 1 ELSE 0 END) AS em_rota,
                        SUM(CASE WHEN status = 'COLETADA' THEN 1 ELSE 0 END) AS coletadas,
                        SUM(CASE WHEN status = 'CANCELADA' THEN 1 ELSE 0 END) AS canceladas
                    FROM solicitacao_coleta
                    """
                ).fetchone()
            )
            peso_row = conn.execute(
                "SELECT COALESCE(SUM(peso_coletado_kg), 0) AS peso_total_kg FROM atendimento_coleta"
            ).fetchone()
            media_row = conn.execute(
                "SELECT ROUND(AVG(nota), 2) AS media_avaliacao, COUNT(*) AS total_avaliacoes FROM avaliacao"
            ).fetchone()

            por_bairro = [
                dict(r)
                for r in conn.execute(
                    """
                    SELECT
                        u.bairro,
                        COUNT(s.id_solicitacao) AS total_solicitacoes,
                        SUM(CASE WHEN s.status = 'COLETADA' THEN 1 ELSE 0 END) AS coletadas,
                        COALESCE(ROUND(SUM(a.peso_coletado_kg), 2), 0) AS peso_coletado_kg
                    FROM solicitacao_coleta s
                    INNER JOIN usuario u ON u.id_usuario = s.id_usuario
                    LEFT JOIN atendimento_coleta a ON a.id_solicitacao = s.id_solicitacao
                    GROUP BY u.bairro
                    ORDER BY total_solicitacoes DESC, u.bairro ASC
                    """
                ).fetchall()
            ]

            por_categoria = [
                dict(r)
                for r in conn.execute(
                    """
                    SELECT
                        c.nome_categoria,
                        COUNT(s.id_solicitacao) AS total_solicitacoes,
                        SUM(CASE WHEN s.status = 'COLETADA' THEN 1 ELSE 0 END) AS coletadas,
                        COALESCE(ROUND(SUM(a.peso_coletado_kg), 2), 0) AS peso_coletado_kg
                    FROM categoria_residuo c
                    LEFT JOIN solicitacao_coleta s ON s.id_categoria = c.id_categoria
                    LEFT JOIN atendimento_coleta a ON a.id_solicitacao = s.id_solicitacao
                    GROUP BY c.id_categoria, c.nome_categoria
                    ORDER BY total_solicitacoes DESC, c.nome_categoria ASC
                    """
                ).fetchall()
            ]

        resumo["peso_total_kg"] = round(float(peso_row["peso_total_kg"] or 0), 2)
        resumo["media_avaliacao"] = media_row["media_avaliacao"] or 0
        resumo["total_avaliacoes"] = media_row["total_avaliacoes"] or 0

        self._send_json(
            {
                "resumo": resumo,
                "por_bairro": por_bairro,
                "por_categoria": por_categoria,
            }
        )

    # ------------------------------------------------------------------
    # Inspeção do Banco SQLite (Evidência em Tempo Real)
    # ------------------------------------------------------------------
    def _handle_db_inspecao(self) -> None:
        user = self._exigir_autenticacao()
        if not user:
            return
        self._send_json(inspecionar_tabelas(self.db_path))

    def _handle_db_reset(self) -> None:
        user = self._exigir_autenticacao()
        if not user:
            return
        init_db(self.db_path, force_reset=True)
        # Mantém a sessão se o usuário original ainda existir no seed
        with get_connection(self.db_path) as conn:
            existe = conn.execute(
                "SELECT id_usuario FROM usuario WHERE id_usuario = ?",
                (user["id_usuario"],),
            ).fetchone()
        if not existe:
            token = self._get_token()
            if token and token in SESSOES_ATIVAS:
                del SESSOES_ATIVAS[token]

        self._send_json(
            {
                "mensagem": "Banco de dados SQLite restaurado para a carga inicial (Seed SQL).",
                "sessao_mantida": bool(existe),
            }
        )


def criar_servidor(host: str = "127.0.0.1", port: int = 8000, db_path: Path | None = None) -> ThreadingHTTPServer:
    target_db = init_db(db_path or DB_PATH)

    class ConfiguredHandler(EcoBairroHandler):
        pass

    ConfiguredHandler.db_path = target_db
    return ThreadingHTTPServer((host, port), ConfiguredHandler)


def main() -> None:
    parser = argparse.ArgumentParser(description="Servidor EcoBairro MVP (API Python + SQLite)")
    parser.add_argument("--host", default="127.0.0.1", help="Endereço de escuta (padrão: 127.0.0.1)")
    parser.add_argument(
        "--port",
        type=int,
        default=int(os.environ.get("PORT", "8000")),
        help="Porta HTTP (padrão: 8000)",
    )
    parser.add_argument(
        "--init-db",
        action="store_true",
        help="Apenas inicializa o banco SQLite e exibe a contagem de registros das tabelas",
    )
    parser.add_argument(
        "--reset-db",
        action="store_true",
        help="Recria o banco SQLite do zero com os dados de demonstração",
    )
    args = parser.parse_args()

    db_file = init_db(DB_PATH, force_reset=args.reset_db)

    if args.init_db or args.reset_db:
        dados = inspecionar_tabelas(db_file)
        print(f"Banco SQLite pronto: {db_file} ({dados['sgbd']})")
        for tabela, qtd in dados["contagens"].items():
            print(f"  - {tabela}: {qtd} registro(s)")
        return

    server = criar_servidor(args.host, args.port, db_file)
    print("=" * 64)
    print("  EcoBairro MVP — Servidor Web + API REST + SQLite 3")
    print(f"  Acesse: http://{args.host}:{args.port}")
    print(f"  Banco:  {db_file}")
    print("  Pressione CTRL+C para encerrar.")
    print("=" * 64)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nServidor encerrado.")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()

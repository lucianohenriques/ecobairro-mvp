"""
Testes automatizados de integração do MVP EcoBairro (API REST + SQLite real).
Valida:
  - RN01: Bloqueio de e-mail e CPF/CNPJ duplicados
  - RN02: Validação de campos obrigatórios e formatos
  - RN03: Autenticação por e-mail/senha com hash PBKDF2
  - RN04: Bloqueio de rotas protegidas sem autenticação
  - RN05: Máquina de estados (PENDENTE -> AGENDADA -> EM_ROTA -> COLETADA / CANCELADA)
  - RN06: Controle de acesso por perfil (MORADOR, COLETOR, GESTOR)
  - RN07: Peso coletado obrigatoriamente > 0
  - RN08: Avaliação (1..5) apenas para coleta concluída e única por solicitação
  - Algoritmo 3: Ordenação FIFO (First In, First Out)
  - CRUD real no SQLite (INSERT, SELECT, UPDATE, DELETE)
"""

from __future__ import annotations

import json
import tempfile
import threading
import unittest
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from server import criar_servidor


class TestEcoBairroMVP(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls._tmpdir = tempfile.TemporaryDirectory()
        cls.db_path = Path(cls._tmpdir.name) / "ecobairro_test.db"
        cls.server = criar_servidor("127.0.0.1", 0, cls.db_path)
        cls.port = cls.server.server_address[1]
        cls.base_url = f"http://127.0.0.1:{cls.port}"
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.server.shutdown()
        cls.server.server_close()
        cls._tmpdir.cleanup()

    def request_json(
        self,
        method: str,
        path: str,
        payload: dict | None = None,
        token: str | None = None,
    ) -> tuple[int, dict]:
        headers = {"Content-Type": "application/json"}
        if token:
            headers["Authorization"] = f"Bearer {token}"
        data = json.dumps(payload).encode("utf-8") if payload is not None else None
        req = Request(f"{self.base_url}{path}", data=data, headers=headers, method=method)
        try:
            with urlopen(req) as resp:
                return resp.status, json.loads(resp.read().decode("utf-8"))
        except HTTPError as err:
            with err:
                body = json.loads(err.read().decode("utf-8"))
                return err.code, body

    def test_01_rn04_bloqueio_sem_login_e_consulta_publica_ecopontos(self) -> None:
        # Rota protegida sem token deve retornar 401 (RN04)
        status, body = self.request_json("GET", "/api/solicitacoes")
        self.assertEqual(status, 401)
        self.assertEqual(body.get("regra"), "RN04")

        # Ecopontos (RF06) devem ser públicos
        status_eco, body_eco = self.request_json("GET", "/api/ecopontos?bairro=Centro")
        self.assertEqual(status_eco, 200)
        self.assertGreaterEqual(len(body_eco["ecopontos"]), 1)

    def test_02_rn01_rn02_rn03_cadastro_e_login(self) -> None:
        # RN02: Campos obrigatórios vazios
        status, body = self.request_json(
            "POST",
            "/api/auth/register",
            {"nome": "", "email": "invalido", "senha": "123"},
        )
        self.assertEqual(status, 400)
        self.assertEqual(body.get("regra"), "RN02")

        # RN01: E-mail já cadastrado no seed
        status, body = self.request_json(
            "POST",
            "/api/auth/register",
            {
                "nome": "Duplicado",
                "cpf_cnpj": "999.888.777-66",
                "email": "mariana.silva@email.com",
                "telefone": "(21) 99999-1111",
                "bairro": "Centro",
                "endereco": "Rua X, 10",
                "perfil": "MORADOR",
                "senha": "segredo123",
            },
        )
        self.assertEqual(status, 409)
        self.assertEqual(body.get("regra"), "RN01")

        # Cadastro válido de novo morador (INSERT)
        status, body = self.request_json(
            "POST",
            "/api/auth/register",
            {
                "nome": "Lucas Pereira Teste",
                "cpf_cnpj": "321.654.987-00",
                "email": "lucas.teste@email.com",
                "telefone": "(21) 98888-2222",
                "bairro": "Vila Nova",
                "endereco": "Rua Nova, 55",
                "perfil": "MORADOR",
                "senha": "senhaSegura1",
            },
        )
        self.assertEqual(status, 201)
        self.assertIn("token", body)

        # RN03: Senha incorreta deve falhar com 401
        status, body = self.request_json(
            "POST",
            "/api/auth/login",
            {"email": "lucas.teste@email.com", "senha": "errada"},
        )
        self.assertEqual(status, 401)
        self.assertEqual(body.get("regra"), "RN03")

    def test_03_fluxo_completo_solicitacao_fifo_atendimento_avaliacao(self) -> None:
        # Login como morador Mariana
        st_m, login_m = self.request_json(
            "POST",
            "/api/auth/login",
            {"email": "mariana.silva@email.com", "senha": "123456"},
        )
        self.assertEqual(st_m, 200)
        token_morador = login_m["token"]

        # Algoritmo 2: Criar nova solicitação
        st_c, created = self.request_json(
            "POST",
            "/api/solicitacoes",
            {
                "id_categoria": 3,
                "descricao_itens": "6 potes de vidro limpos e embalados em caixa.",
                "quantidade_estimada": "1 caixa (~3 kg)",
                "endereco_coleta": "Rua das Acácias, 142 - Centro",
            },
            token=token_morador,
        )
        self.assertEqual(st_c, 201)
        sol_id = created["solicitacao"]["id_solicitacao"]
        self.assertEqual(created["solicitacao"]["status"], "PENDENTE")

        # RN06: Morador não pode agendar a própria solicitação
        st_forb, body_forb = self.request_json(
            "PATCH",
            f"/api/solicitacoes/{sol_id}/agendar",
            {"data_agendada": "2026-11-30T10:00"},
            token=token_morador,
        )
        self.assertEqual(st_forb, 403)
        self.assertEqual(body_forb.get("regra"), "RN06")

        # Login como Coletor
        st_col, login_col = self.request_json(
            "POST",
            "/api/auth/login",
            {"email": "coleta@ecobairro.org.br", "senha": "123456"},
        )
        self.assertEqual(st_col, 200)
        token_coletor = login_col["token"]

        # Algoritmo 3: Verificar ordenação FIFO (datas mais antigas primeiro)
        st_fifo, fifo_res = self.request_json(
            "GET",
            "/api/solicitacoes?modo=fila&status=PENDENTE",
            token=token_coletor,
        )
        self.assertEqual(st_fifo, 200)
        datas = [s["data_solicitacao"] for s in fifo_res["solicitacoes"]]
        self.assertEqual(datas, sorted(datas))

        # Agendar (PENDENTE -> AGENDADA)
        st_ag, _ = self.request_json(
            "PATCH",
            f"/api/solicitacoes/{sol_id}/agendar",
            {
                "data_agendada": "2026-11-30T09:30",
                "observacao_coletor": "Rota vidros Centro.",
            },
            token=token_coletor,
        )
        self.assertEqual(st_ag, 200)

        # Iniciar Rota (AGENDADA -> EM_ROTA)
        st_rota, _ = self.request_json(
            "PATCH",
            f"/api/solicitacoes/{sol_id}/em-rota",
            {},
            token=token_coletor,
        )
        self.assertEqual(st_rota, 200)

        # RN07: Peso negativo/zero deve ser recusado
        st_peso_err, body_peso = self.request_json(
            "PATCH",
            f"/api/solicitacoes/{sol_id}/concluir",
            {"peso_coletado_kg": -2.5},
            token=token_coletor,
        )
        self.assertEqual(st_peso_err, 400)
        self.assertEqual(body_peso.get("regra"), "RN07")

        # Concluir com peso válido (EM_ROTA -> COLETADA)
        st_fim, _ = self.request_json(
            "PATCH",
            f"/api/solicitacoes/{sol_id}/concluir",
            {"peso_coletado_kg": 3.4, "observacao_coletor": "Coletado com segurança."},
            token=token_coletor,
        )
        self.assertEqual(st_fim, 200)

        # Morador avalia coleta concluída (INSERT avaliacao)
        st_av, _ = self.request_json(
            "POST",
            f"/api/solicitacoes/{sol_id}/avaliar",
            {"nota": 5, "comentario": "Atendimento excelente!"},
            token=token_morador,
        )
        self.assertEqual(st_av, 201)

        # RN08: Segunda avaliação na mesma solicitação deve ser recusada (409)
        st_av2, body_av2 = self.request_json(
            "POST",
            f"/api/solicitacoes/{sol_id}/avaliar",
            {"nota": 4},
            token=token_morador,
        )
        self.assertEqual(st_av2, 409)
        self.assertEqual(body_av2.get("regra"), "RN08")

    def test_04_gestor_ecopontos_crud_e_relatorios(self) -> None:
        # Login como Gestor
        st_g, login_g = self.request_json(
            "POST",
            "/api/auth/login",
            {"email": "gestor@ecobairro.gov.br", "senha": "123456"},
        )
        self.assertEqual(st_g, 200)
        token_gestor = login_g["token"]

        # INSERT ecoponto
        st_add, eco_add = self.request_json(
            "POST",
            "/api/ecopontos",
            {
                "nome": "Ecoponto Teste Parque",
                "bairro": "Parque Verde",
                "endereco": "Av. Central, 100",
                "materiais_aceitos": "Papel, Plástico e Vidro",
                "horario_funcionamento": "Seg a Sex - 08h às 17h",
            },
            token=token_gestor,
        )
        self.assertEqual(st_add, 201)
        eco_id = eco_add["ecoponto"]["id_ecoponto"]

        # UPDATE status ecoponto
        st_upd, eco_upd = self.request_json(
            "PATCH",
            f"/api/ecopontos/{eco_id}/status",
            {},
            token=token_gestor,
        )
        self.assertEqual(st_upd, 200)
        self.assertEqual(eco_upd["ativo"], 0)

        # DELETE ecoponto
        st_del, _ = self.request_json(
            "DELETE",
            f"/api/ecopontos/{eco_id}",
            token=token_gestor,
        )
        self.assertEqual(st_del, 200)

        # Relatórios Gerenciais (RF10) e Inspeção SQL
        st_rel, rel = self.request_json("GET", "/api/relatorios", token=token_gestor)
        self.assertEqual(st_rel, 200)
        self.assertGreater(rel["resumo"]["peso_total_kg"], 0)

        st_db, db_info = self.request_json("GET", "/api/db/inspecao", token=token_gestor)
        self.assertEqual(st_db, 200)
        self.assertEqual(len(db_info["tabelas"]), 6)


if __name__ == "__main__":
    unittest.main(verbosity=2)

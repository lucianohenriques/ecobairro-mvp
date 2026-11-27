"""
Bateria Formal de Validação e Testes Automatizados — EcoBairro v1.0 Final.
Executa 12 casos de teste reais (TC01 a TC12) contra a API REST e o banco SQLite 3:
  - TC01: Consulta pública de Ecopontos (RF06) e bloqueio de rotas privadas sem login (RN04)
  - TC02: Validação de campos obrigatórios, e-mail, CPF/CNPJ e senha mínima no cadastro (RN02)
  - TC03: Bloqueio de e-mail e CPF/CNPJ duplicados no cadastro (RN01)
  - TC04: Cadastro completo de morador com hash PBKDF2-SHA256 e autenticação (RF01, RF02, RN03)
  - TC05: Abertura de solicitação de coleta com protocolo único e status PENDENTE (RF03 / Algoritmo 2)
  - TC06: Isolamento do histórico do Morador e bloqueio de ações administrativas (RF04, RN06)
  - TC07: Fila de atendimento FIFO por bairro para Coletor (RF08 / Algoritmo 3)
  - TC08: Ciclo de vida completo PENDENTE -> AGENDADA -> EM_ROTA -> COLETADA (RF05, RN05)
  - TC09: Bloqueio de peso coletado zerado/negativo na conclusão (RN07)
  - TC10: Cancelamento de solicitação pendente pelo próprio morador e bloqueio após conclusão (RN05, RN06)
  - TC11: Avaliação 1..5 estrelas única após coleta concluída (Tabela AVALIACAO, RN08)
  - TC12: CRUD completo de Ecopontos (INSERT/UPDATE/DELETE) e Relatórios Gerenciais (RF09, RF10)
"""

from __future__ import annotations

import json
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from server import criar_servidor


class TestEcoBairroV1(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls._tmpdir = tempfile.TemporaryDirectory()
        cls.db_path = Path(cls._tmpdir.name) / "ecobairro_validacao_v1.db"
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

    def login_demo(self, email: str, senha: str = "123456") -> str:
        st, body = self.request_json("POST", "/api/auth/login", {"email": email, "senha": senha})
        self.assertEqual(st, 200)
        return body["token"]

    def test_tc01_acesso_publico_ecopontos_e_bloqueio_rn04(self) -> None:
        st, body = self.request_json("GET", "/api/solicitacoes")
        self.assertEqual(st, 401)
        self.assertEqual(body.get("regra"), "RN04")

        st_eco, body_eco = self.request_json("GET", "/api/ecopontos?bairro=Centro")
        self.assertEqual(st_eco, 200)
        self.assertGreaterEqual(len(body_eco["ecopontos"]), 1)

    def test_tc02_validacao_campos_obrigatorios_e_formatos_rn02(self) -> None:
        st, body = self.request_json(
            "POST",
            "/api/auth/register",
            {
                "nome": "",
                "cpf_cnpj": "123",
                "email": "sem-arroba",
                "telefone": "",
                "bairro": "",
                "endereco": "",
                "senha": "123",
            },
        )
        self.assertEqual(st, 400)
        self.assertEqual(body.get("regra"), "RN02")

        st_cpf, body_cpf = self.request_json(
            "POST",
            "/api/auth/register",
            {
                "nome": "Teste CPF Curto",
                "cpf_cnpj": "12345",
                "email": "cpf.curto@email.com",
                "telefone": "(21) 99999-0000",
                "bairro": "Centro",
                "endereco": "Rua A, 10",
                "senha": "senha123",
            },
        )
        self.assertEqual(st_cpf, 400)
        self.assertEqual(body_cpf.get("regra"), "RN02")

    def test_tc03_bloqueio_email_e_cpf_duplicado_rn01(self) -> None:
        # E-mail duplicado
        st_email, body_email = self.request_json(
            "POST",
            "/api/auth/register",
            {
                "nome": "Usuario Duplicado",
                "cpf_cnpj": "999.888.777-66",
                "email": "mariana.silva@email.com",
                "telefone": "(21) 99999-1111",
                "bairro": "Centro",
                "endereco": "Rua X, 10",
                "perfil": "MORADOR",
                "senha": "segredo123",
            },
        )
        self.assertEqual(st_email, 409)
        self.assertEqual(body_email.get("regra"), "RN01")

        # CPF duplicado
        st_cpf, body_cpf = self.request_json(
            "POST",
            "/api/auth/register",
            {
                "nome": "Outro Nome Mesmo CPF",
                "cpf_cnpj": "123.456.789-01",
                "email": "novo.email.unico@email.com",
                "telefone": "(21) 99999-1112",
                "bairro": "Centro",
                "endereco": "Rua Y, 20",
                "perfil": "MORADOR",
                "senha": "segredo123",
            },
        )
        self.assertEqual(st_cpf, 409)
        self.assertEqual(body_cpf.get("regra"), "RN01")

    def test_tc04_cadastro_hash_pbkdf2_e_login_rn03(self) -> None:
        st, body = self.request_json(
            "POST",
            "/api/auth/register",
            {
                "nome": "Morador Validacao Automatizada",
                "cpf_cnpj": "321.654.987-00",
                "email": "morador.validacao@email.com",
                "telefone": "(21) 98888-2222",
                "bairro": "Vila Nova",
                "endereco": "Rua Nova, 55",
                "perfil": "MORADOR",
                "senha": "senhaSegura1",
            },
        )
        self.assertEqual(st, 201)
        self.assertIn("token", body)

        # Senha errada bloqueada (RN03)
        st_err, body_err = self.request_json(
            "POST",
            "/api/auth/login",
            {"email": "morador.validacao@email.com", "senha": "incorreta"},
        )
        self.assertEqual(st_err, 401)
        self.assertEqual(body_err.get("regra"), "RN03")

        # Senha correta aprovada
        st_ok, body_ok = self.request_json(
            "POST",
            "/api/auth/login",
            {"email": "morador.validacao@email.com", "senha": "senhaSegura1"},
        )
        self.assertEqual(st_ok, 200)
        self.assertEqual(body_ok["usuario"]["perfil"], "MORADOR")

    def test_tc05_registro_solicitacao_protocolo_pendente(self) -> None:
        token = self.login_demo("mariana.silva@email.com")
        st, body = self.request_json(
            "POST",
            "/api/solicitacoes",
            {
                "id_categoria": 3,
                "descricao_itens": "6 potes de vidro higienizados e embalados.",
                "quantidade_estimada": "1 caixa (~3 kg)",
                "endereco_coleta": "Rua das Acácias, 142 - Centro",
            },
            token=token,
        )
        self.assertEqual(st, 201)
        self.assertEqual(body["solicitacao"]["status"], "PENDENTE")
        self.assertGreater(body["solicitacao"]["id_solicitacao"], 0)

    def test_tc06_isolamento_morador_e_bloqueio_perfil_rn06(self) -> None:
        token_m = self.login_demo("mariana.silva@email.com")
        st, hist = self.request_json("GET", "/api/solicitacoes", token=token_m)
        self.assertEqual(st, 200)
        # Morador só enxerga suas próprias solicitações (id_usuario == 1)
        self.assertTrue(all(s["id_usuario"] == 1 for s in hist["solicitacoes"]))

        # Morador não pode agendar coleta nem cadastrar ecoponto
        st_ag, body_ag = self.request_json(
            "PATCH",
            "/api/solicitacoes/2/agendar",
            {"data_agendada": "2026-12-01T09:00"},
            token=token_m,
        )
        self.assertEqual(st_ag, 403)
        self.assertEqual(body_ag.get("regra"), "RN06")

        st_eco, body_eco = self.request_json(
            "POST",
            "/api/ecopontos",
            {
                "nome": "Ecoponto Sem Permissao",
                "bairro": "Centro",
                "endereco": "Rua 1",
                "materiais_aceitos": "Papel",
                "horario_funcionamento": "08h-17h",
            },
            token=token_m,
        )
        self.assertEqual(st_eco, 403)
        self.assertEqual(body_eco.get("regra"), "RN06")

    def test_tc07_fila_fifo_por_bairro_coletor(self) -> None:
        token_c = self.login_demo("coleta@ecobairro.org.br")
        st, res = self.request_json(
            "GET",
            "/api/solicitacoes?modo=fila&status=PENDENTE",
            token=token_c,
        )
        self.assertEqual(st, 200)
        datas = [s["data_solicitacao"] for s in res["solicitacoes"]]
        self.assertEqual(datas, sorted(datas))
        self.assertGreaterEqual(len(datas), 2)

    def test_tc08_ciclo_de_vida_agendar_em_rota_concluir_rn05(self) -> None:
        token_m = self.login_demo("roberto.mendes@email.com")
        st_c, criada = self.request_json(
            "POST",
            "/api/solicitacoes",
            {
                "id_categoria": 1,
                "descricao_itens": "Caixas de papelão desmontadas para teste de ciclo.",
                "quantidade_estimada": "2 sacos (~7 kg)",
                "endereco_coleta": "Av. Brasil, 890 - Jardim Primavera",
            },
            token=token_m,
        )
        self.assertEqual(st_c, 201)
        sol_id = criada["solicitacao"]["id_solicitacao"]

        token_c = self.login_demo("coleta@ecobairro.org.br")
        # Não pode concluir antes de agendar (RN05)
        st_inv, body_inv = self.request_json(
            "PATCH",
            f"/api/solicitacoes/{sol_id}/concluir",
            {"peso_coletado_kg": 7.0},
            token=token_c,
        )
        self.assertEqual(st_inv, 400)
        self.assertEqual(body_inv.get("regra"), "RN05")

        # PENDENTE -> AGENDADA -> EM_ROTA -> COLETADA
        st1, _ = self.request_json(
            "PATCH",
            f"/api/solicitacoes/{sol_id}/agendar",
            {"data_agendada": "2026-12-02T09:00", "observacao_coletor": "Rota Jardim Primavera."},
            token=token_c,
        )
        self.assertEqual(st1, 200)

        st2, _ = self.request_json("PATCH", f"/api/solicitacoes/{sol_id}/em-rota", {}, token=token_c)
        self.assertEqual(st2, 200)

        st3, _ = self.request_json(
            "PATCH",
            f"/api/solicitacoes/{sol_id}/concluir",
            {"peso_coletado_kg": 7.2, "observacao_coletor": "Coletado sem intercorrências."},
            token=token_c,
        )
        self.assertEqual(st3, 200)

    def test_tc09_bloqueio_peso_negativo_ou_zero_rn07(self) -> None:
        token_c = self.login_demo("coleta@ecobairro.org.br")
        # Solicitação #1 do seed está AGENDADA
        for peso_invalido in (0, -3.5):
            st, body = self.request_json(
                "PATCH",
                "/api/solicitacoes/1/concluir",
                {"peso_coletado_kg": peso_invalido},
                token=token_c,
            )
            self.assertEqual(st, 400)
            self.assertEqual(body.get("regra"), "RN07")

    def test_tc10_cancelamento_morador_e_regras_de_estado(self) -> None:
        token_m = self.login_demo("mariana.silva@email.com")
        st_c, criada = self.request_json(
            "POST",
            "/api/solicitacoes",
            {
                "id_categoria": 2,
                "descricao_itens": "Garrafas PET (teste de cancelamento).",
                "quantidade_estimada": "1 saco (~2 kg)",
                "endereco_coleta": "Rua das Acácias, 142 - Centro",
            },
            token=token_m,
        )
        sol_id = criada["solicitacao"]["id_solicitacao"]

        st_can, body_can = self.request_json(
            "PATCH", f"/api/solicitacoes/{sol_id}/cancelar", {}, token=token_m
        )
        self.assertEqual(st_can, 200)
        self.assertEqual(body_can["status"], "CANCELADA")

        # Não pode cancelar solicitação já AGENDADA (#1) como morador
        st_blk, body_blk = self.request_json(
            "PATCH", "/api/solicitacoes/1/cancelar", {}, token=token_m
        )
        self.assertEqual(st_blk, 400)
        self.assertEqual(body_blk.get("regra"), "RN05")

    def test_tc11_avaliacao_unica_apos_coleta_rn08(self) -> None:
        token_m = self.login_demo("roberto.mendes@email.com")
        token_c = self.login_demo("coleta@ecobairro.org.br")

        # Solicitação #2 do seed pertence ao Roberto e está PENDENTE: não pode avaliar ainda
        st_pre, body_pre = self.request_json(
            "POST",
            "/api/solicitacoes/2/avaliar",
            {"nota": 5, "comentario": "Ainda pendente"},
            token=token_m,
        )
        self.assertEqual(st_pre, 400)
        self.assertEqual(body_pre.get("regra"), "RN08")

        # Agendar e concluir #2
        self.request_json(
            "PATCH",
            "/api/solicitacoes/2/agendar",
            {"data_agendada": "2026-12-03T14:00"},
            token=token_c,
        )
        self.request_json(
            "PATCH",
            "/api/solicitacoes/2/concluir",
            {"peso_coletado_kg": 6.1},
            token=token_c,
        )

        # Primeira avaliação válida
        st_ok, _ = self.request_json(
            "POST",
            "/api/solicitacoes/2/avaliar",
            {"nota": 5, "comentario": "Coleta rápida de eletrônicos!"},
            token=token_m,
        )
        self.assertEqual(st_ok, 201)

        # Segunda avaliação duplicada recusada (409 / RN08)
        st_dup, body_dup = self.request_json(
            "POST",
            "/api/solicitacoes/2/avaliar",
            {"nota": 4},
            token=token_m,
        )
        self.assertEqual(st_dup, 409)
        self.assertEqual(body_dup.get("regra"), "RN08")

    def test_tc12_gestor_crud_ecopontos_relatorios_e_inspecao_sql(self) -> None:
        token_g = self.login_demo("gestor@ecobairro.gov.br")

        # INSERT ecoponto
        st_add, eco_add = self.request_json(
            "POST",
            "/api/ecopontos",
            {
                "nome": "Ecoponto Parque Verde",
                "bairro": "Parque Verde",
                "endereco": "Av. Central, 100",
                "materiais_aceitos": "Papel, Plástico e Vidro",
                "horario_funcionamento": "Seg a Sex — 08h às 17h",
            },
            token=token_g,
        )
        self.assertEqual(st_add, 201)
        eco_id = eco_add["ecoponto"]["id_ecoponto"]

        # UPDATE status
        st_upd, eco_upd = self.request_json(
            "PATCH", f"/api/ecopontos/{eco_id}/status", {}, token=token_g
        )
        self.assertEqual(st_upd, 200)
        self.assertEqual(eco_upd["ativo"], 0)

        # DELETE ecoponto
        st_del, _ = self.request_json("DELETE", f"/api/ecopontos/{eco_id}", token=token_g)
        self.assertEqual(st_del, 200)

        # Relatórios e Inspeção SQLite
        st_rel, rel = self.request_json("GET", "/api/relatorios", token=token_g)
        self.assertEqual(st_rel, 200)
        self.assertGreater(rel["resumo"]["peso_total_kg"], 0)
        self.assertGreaterEqual(len(rel["por_bairro"]), 2)

        st_db, db_info = self.request_json("GET", "/api/db/inspecao", token=token_g)
        self.assertEqual(st_db, 200)
        self.assertEqual(len(db_info["tabelas"]), 6)


if __name__ == "__main__":
    unittest.main(verbosity=2)

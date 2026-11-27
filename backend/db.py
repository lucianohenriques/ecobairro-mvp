"""
Módulo de acesso e inicialização do banco de dados SQLite do EcoBairro.
Utiliza exclusivamente a biblioteca padrão do Python (sqlite3 + hashlib).
"""

from __future__ import annotations

from contextlib import contextmanager
import hashlib
import hmac
import os
import secrets
import sqlite3
from pathlib import Path
from typing import Iterator

BASE_DIR = Path(__file__).resolve().parent.parent
DATABASE_DIR = BASE_DIR / "database"
DB_PATH = DATABASE_DIR / "ecobairro.db"
SCHEMA_PATH = DATABASE_DIR / "ecobairro_sqlite.sql"

PBKDF2_ITERATIONS = 100_000


def gerar_hash_senha(senha: str, salt: str | None = None) -> str:
    """Gera hash criptográfico seguro usando PBKDF2-HMAC-SHA256 (RNF01)."""
    salt_hex = salt or secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac(
        "sha256",
        senha.encode("utf-8"),
        salt_hex.encode("utf-8"),
        PBKDF2_ITERATIONS,
    )
    return f"pbkdf2_sha256${PBKDF2_ITERATIONS}${salt_hex}${dk.hex()}"


def verificar_senha(senha: str, senha_hash: str) -> bool:
    """Valida uma senha em texto puro contra o hash PBKDF2 armazenado."""
    try:
        algoritmo, iteracoes_str, salt_hex, hash_esperado = senha_hash.split("$")
        if algoritmo != "pbkdf2_sha256":
            return False
        dk = hashlib.pbkdf2_hmac(
            "sha256",
            senha.encode("utf-8"),
            salt_hex.encode("utf-8"),
            int(iteracoes_str),
        )
        return hmac.compare_digest(dk.hex(), hash_esperado)
    except ValueError:
        return False


@contextmanager
def get_connection(db_path: Path | None = None) -> Iterator[sqlite3.Connection]:
    """Abre conexão SQLite com chaves estrangeiras habilitadas e fecha ao sair do bloco."""
    target = db_path or DB_PATH
    target.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(target))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    try:
        yield conn
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def _popular_seed(conn: sqlite3.Connection) -> None:
    """Insere os registros iniciais de demonstração alinhados às Atividades 1 e 2."""
    usuarios_seed = [
        (
            "Mariana Silva Oliveira",
            "123.456.789-01",
            "mariana.silva@email.com",
            "(21) 98765-4321",
            "Centro",
            "Rua das Acácias, 142 - Apt 201",
            "MORADOR",
            gerar_hash_senha("123456", salt="ecobairro_seed_01"),
            "2026-11-10 08:30:00",
        ),
        (
            "Roberto Carlos Mendes",
            "234.567.890-12",
            "roberto.mendes@email.com",
            "(21) 99123-4567",
            "Jardim Primavera",
            "Av. Brasil, 890 - Casa 2",
            "MORADOR",
            gerar_hash_senha("123456", salt="ecobairro_seed_02"),
            "2026-11-12 10:15:00",
        ),
        (
            "Cooperativa Verde Vida",
            "12.345.678/0001-90",
            "coleta@ecobairro.org.br",
            "(21) 3344-5566",
            "Centro",
            "Galpão Industrial, Lote 10",
            "COLETOR",
            gerar_hash_senha("123456", salt="ecobairro_seed_03"),
            "2026-11-01 09:00:00",
        ),
        (
            "Secretaria Municipal de Meio Ambiente",
            "98.765.432/0001-10",
            "gestor@ecobairro.gov.br",
            "(21) 3300-1000",
            "Centro",
            "Praça Cívica, 50 - Bloco B",
            "GESTOR",
            gerar_hash_senha("123456", salt="ecobairro_seed_04"),
            "2026-11-01 08:00:00",
        ),
    ]
    conn.executemany(
        """
        INSERT INTO usuario
            (nome, cpf_cnpj, email, telefone, bairro, endereco, perfil, senha_hash, data_cadastro)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        usuarios_seed,
    )

    categorias_seed = [
        (
            "Papel e Papelão",
            "Desmontar caixas, manter seco e livre de restos de gordura ou alimentos.",
        ),
        (
            "Plástico e PET",
            "Esvaziar e enxaguar garrafas e potes; amassar para reduzir volume.",
        ),
        (
            "Vidro",
            "Embalar peças quebradas em jornal ou caixa rígida identificada para segurança do coletor.",
        ),
        (
            "Metal e Alumínio",
            "Esvaziar latas de bebidas e alimentos; evitar mistura com resíduos orgânicos.",
        ),
        (
            "Lixo Eletrônico",
            "Separar cabos, pilhas, baterias, celulares e monitores sem desmontar componentes internos.",
        ),
        (
            "Volumosos",
            "Móveis inservíveis e eletrodomésticos grandes devem ficar em área acessível para retirada.",
        ),
    ]
    conn.executemany(
        """
        INSERT INTO categoria_residuo (nome_categoria, orientacao_descarte)
        VALUES (?, ?)
        """,
        categorias_seed,
    )

    solicitacoes_seed = [
        (
            1,
            1,
            "4 caixas de papelão grandes desmontadas e pilhas de revistas antigas.",
            "2 sacos grandes (~9 kg)",
            "Rua das Acácias, 142 - Apt 201, Centro",
            "2026-11-22 09:15:00",
            "AGENDADA",
        ),
        (
            2,
            5,
            "1 monitor LCD antigo, 2 teclados USB e cabos de rede diversos.",
            "1 caixa média (~6 kg)",
            "Av. Brasil, 890 - Casa 2, Jardim Primavera",
            "2026-11-23 14:30:00",
            "PENDENTE",
        ),
        (
            1,
            2,
            "Garrafas PET e embalagens plásticas de limpeza higienizadas.",
            "2 sacos (~5 kg)",
            "Rua das Acácias, 142 - Apt 201, Centro",
            "2026-11-18 10:00:00",
            "COLETADA",
        ),
        (
            2,
            4,
            "Latas de alumínio amassadas e tampas metálicas separadas.",
            "1 saco grande (~4 kg)",
            "Av. Brasil, 890 - Casa 2, Jardim Primavera",
            "2026-11-24 11:20:00",
            "PENDENTE",
        ),
    ]
    conn.executemany(
        """
        INSERT INTO solicitacao_coleta
            (id_usuario, id_categoria, descricao_itens, quantidade_estimada, endereco_coleta, data_solicitacao, status)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        solicitacoes_seed,
    )

    atendimentos_seed = [
        (
            1,
            3,
            "2026-11-28 09:00:00",
            None,
            None,
            "Rota matinal do Centro confirmada.",
        ),
        (
            3,
            3,
            "2026-11-20 09:30:00",
            "2026-11-20 10:10:00",
            5.40,
            "Material limpo, bem separado e pronto na portaria.",
        ),
    ]
    conn.executemany(
        """
        INSERT INTO atendimento_coleta
            (id_solicitacao, id_coletor, data_agendada, data_conclusao, peso_coletado_kg, observacao_coletor)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        atendimentos_seed,
    )

    avaliacoes_seed = [
        (
            3,
            5,
            "Equipe super pontual e atenciosa! Excelente iniciativa para o bairro.",
            "2026-11-20 12:00:00",
        ),
    ]
    conn.executemany(
        """
        INSERT INTO avaliacao (id_solicitacao, nota, comentario, data_avaliacao)
        VALUES (?, ?, ?, ?)
        """,
        avaliacoes_seed,
    )

    ecopontos_seed = [
        (
            "Ecoponto Central Praça Verde",
            "Centro",
            "Rua Coronel Moreira, 210 - Centro",
            "Papel, Plástico, Vidro, Metal e Óleo de Cozinha",
            "Seg a Sáb — 08h às 17h",
            1,
        ),
        (
            "Ecoponto Jardim Primavera",
            "Jardim Primavera",
            "Av. das Flores, 540 - Jardim Primavera",
            "Papel, Plástico, Metal, Lixo Eletrônico e Pilhas",
            "Seg a Sex — 08h às 18h",
            1,
        ),
        (
            "Ecoponto Vila Nova Sustentável",
            "Vila Nova",
            "Rua São Jorge, 88 - Vila Nova",
            "Volumosos, Eletrônicos, Vidro e Recicláveis Gerais",
            "Ter a Dom — 09h às 16h",
            1,
        ),
    ]
    conn.executemany(
        """
        INSERT INTO ecoponto
            (nome, bairro, endereco, materiais_aceitos, horario_funcionamento, ativo)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        ecopontos_seed,
    )


def init_db(db_path: Path | None = None, force_reset: bool = False) -> Path:
    """Cria o esquema SQLite e popula os dados iniciais se o banco estiver vazio."""
    target = db_path or DB_PATH
    if force_reset and target.exists():
        os.remove(target)

    schema_sql = SCHEMA_PATH.read_text(encoding="utf-8")
    with get_connection(target) as conn:
        conn.executescript(schema_sql)
        total_usuarios = conn.execute("SELECT COUNT(*) FROM usuario").fetchone()[0]
        if total_usuarios == 0:
            _popular_seed(conn)
            conn.commit()
    return target


def serializar_usuario(row: sqlite3.Row) -> dict:
    """Remove o hash completo da senha ao retornar dados de usuário na API."""
    return {
        "id_usuario": row["id_usuario"],
        "nome": row["nome"],
        "cpf_cnpj": row["cpf_cnpj"],
        "email": row["email"],
        "telefone": row["telefone"],
        "bairro": row["bairro"],
        "endereco": row["endereco"],
        "perfil": row["perfil"],
        "data_cadastro": row["data_cadastro"],
    }


def inspecionar_tabelas(db_path: Path | None = None) -> dict:
    """Retorna os registros reais de todas as tabelas do SQLite para evidência."""
    target = db_path or DB_PATH
    with get_connection(target) as conn:
        usuarios = []
        for row in conn.execute("SELECT * FROM usuario ORDER BY id_usuario"):
            item = dict(row)
            # Exibe apenas o algoritmo + prefixo do hash para evidenciar RNF01 sem expor o hash completo
            partes = item["senha_hash"].split("$")
            item["senha_hash_resumo"] = (
                f"{partes[0]}${partes[1]}${partes[2][:8]}...{partes[3][:10]}..."
                if len(partes) == 4
                else "hash_protegido"
            )
            del item["senha_hash"]
            usuarios.append(item)

        categorias = [
            dict(r)
            for r in conn.execute(
                "SELECT * FROM categoria_residuo ORDER BY id_categoria"
            )
        ]
        solicitacoes = [
            dict(r)
            for r in conn.execute(
                "SELECT * FROM solicitacao_coleta ORDER BY id_solicitacao"
            )
        ]
        atendimentos = [
            dict(r)
            for r in conn.execute(
                "SELECT * FROM atendimento_coleta ORDER BY id_atendimento"
            )
        ]
        avaliacoes = [
            dict(r)
            for r in conn.execute("SELECT * FROM avaliacao ORDER BY id_avaliacao")
        ]
        ecopontos = [
            dict(r)
            for r in conn.execute("SELECT * FROM ecoponto ORDER BY id_ecoponto")
        ]

    return {
        "arquivo_banco": str(target.name),
        "sgbd": f"SQLite {sqlite3.sqlite_version}",
        "contagens": {
            "usuario": len(usuarios),
            "categoria_residuo": len(categorias),
            "solicitacao_coleta": len(solicitacoes),
            "atendimento_coleta": len(atendimentos),
            "avaliacao": len(avaliacoes),
            "ecoponto": len(ecopontos),
        },
        "tabelas": {
            "usuario": usuarios,
            "categoria_residuo": categorias,
            "solicitacao_coleta": solicitacoes,
            "atendimento_coleta": atendimentos,
            "avaliacao": avaliacoes,
            "ecoponto": ecopontos,
        },
    }

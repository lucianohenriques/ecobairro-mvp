"""
Utilitário de linha de comando para inspecionar os registros reais do SQLite.
Útil para conferência e geração de evidências do banco de dados da Atividade 3.

Uso:
  python database/verificar_banco.py
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from backend.db import DB_PATH, get_connection, init_db


def imprimir_tabela(titulo: str, colunas: list[str], linhas: list[tuple]) -> None:
    print(f"\n=== {titulo} ({len(linhas)} registro(s)) ===")
    if not linhas:
        print("(sem registros)")
        return
    larguras = [len(c) for c in colunas]
    for row in linhas:
        for i, val in enumerate(row):
            larguras[i] = max(larguras[i], len(str(val)))
    sep = "+-" + "-+-".join("-" * w for w in larguras) + "-+"
    cab = "| " + " | ".join(colunas[i].ljust(larguras[i]) for i in range(len(colunas))) + " |"
    print(sep)
    print(cab)
    print(sep)
    for row in linhas:
        print("| " + " | ".join(str(row[i]).ljust(larguras[i]) for i in range(len(colunas))) + " |")
    print(sep)


def main() -> None:
    db_file = init_db(DB_PATH)
    print(f"Banco SQLite inspecionado: {db_file}")

    with get_connection(db_file) as conn:
        imprimir_tabela(
            "TABELA: usuario",
            ["id", "nome", "cpf_cnpj", "email", "bairro", "perfil"],
            [
                (r["id_usuario"], r["nome"], r["cpf_cnpj"], r["email"], r["bairro"], r["perfil"])
                for r in conn.execute("SELECT * FROM usuario ORDER BY id_usuario")
            ],
        )
        imprimir_tabela(
            "TABELA: categoria_residuo",
            ["id", "nome_categoria", "orientacao_descarte"],
            [
                (r["id_categoria"], r["nome_categoria"], r["orientacao_descarte"][:60] + "...")
                for r in conn.execute("SELECT * FROM categoria_residuo ORDER BY id_categoria")
            ],
        )
        imprimir_tabela(
            "TABELA: solicitacao_coleta",
            ["id", "id_usr", "id_cat", "quantidade_estimada", "data_solicitacao", "status"],
            [
                (
                    r["id_solicitacao"],
                    r["id_usuario"],
                    r["id_categoria"],
                    r["quantidade_estimada"],
                    r["data_solicitacao"],
                    r["status"],
                )
                for r in conn.execute("SELECT * FROM solicitacao_coleta ORDER BY id_solicitacao")
            ],
        )
        imprimir_tabela(
            "TABELA: atendimento_coleta",
            ["id", "id_sol", "id_col", "data_agendada", "data_conclusao", "peso_kg"],
            [
                (
                    r["id_atendimento"],
                    r["id_solicitacao"],
                    r["id_coletor"],
                    r["data_agendada"],
                    r["data_conclusao"] or "-",
                    r["peso_coletado_kg"] if r["peso_coletado_kg"] is not None else "-",
                )
                for r in conn.execute("SELECT * FROM atendimento_coleta ORDER BY id_atendimento")
            ],
        )
        imprimir_tabela(
            "TABELA: avaliacao",
            ["id", "id_sol", "nota", "comentario", "data_avaliacao"],
            [
                (
                    r["id_avaliacao"],
                    r["id_solicitacao"],
                    f"{r['nota']}/5",
                    (r["comentario"] or "-")[:48],
                    r["data_avaliacao"],
                )
                for r in conn.execute("SELECT * FROM avaliacao ORDER BY id_avaliacao")
            ],
        )
        imprimir_tabela(
            "TABELA: ecoponto",
            ["id", "nome", "bairro", "horario_funcionamento", "ativo"],
            [
                (r["id_ecoponto"], r["nome"], r["bairro"], r["horario_funcionamento"], r["ativo"])
                for r in conn.execute("SELECT * FROM ecoponto ORDER BY id_ecoponto")
            ],
        )


if __name__ == "__main__":
    main()

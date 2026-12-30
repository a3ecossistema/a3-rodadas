"""Testes do motor: formulas do spec e regra do selo.

Roda com: python3 a3-autonomia/tests/test_motores.py
Sem dependencia externa; cria um banco temporario.
"""
import os
import sqlite3
import sys
import tempfile

AQUI = os.path.dirname(os.path.abspath(__file__))
BASE = os.path.dirname(AQUI)
sys.path.insert(0, os.path.join(BASE, "backend", "database"))
sys.path.insert(0, os.path.join(BASE, "backend", "engines"))

import nucleo          # noqa: E402
import atrito          # noqa: E402
import simulacao       # noqa: E402

FALHAS = []


def checar(nome, condicao, detalhe=""):
    if condicao:
        print("ok   %s" % nome)
    else:
        print("FALHA %s %s" % (nome, detalhe))
        FALHAS.append(nome)


def banco_temporario():
    caminho = os.path.join(tempfile.mkdtemp(), "teste.db")
    con = sqlite3.connect(caminho)
    con.row_factory = sqlite3.Row
    with open(os.path.join(BASE, "backend", "database", "schema.sql"), encoding="utf-8") as f:
        con.executescript(f.read())
    return con


def main():
    # 1) nucleo recusa estado invalido
    con = banco_temporario()
    try:
        nucleo.gravar(con, "cycles", {"id": "x", "estado": "achismo", "origem": "teste"})
        checar("nucleo recusa estado invalido", False)
    except ValueError:
        checar("nucleo recusa estado invalido", True)

    # 2) nucleo recusa registro sem origem
    try:
        nucleo.gravar(con, "cycles", {"id": "y", "estado": nucleo.MEDIDO})
        checar("nucleo recusa registro sem origem", False)
    except ValueError:
        checar("nucleo recusa registro sem origem", True)

    # 3) faixa de atrito do spec
    checar("faixa 10% e baixo", atrito.faixa_de(0.10).startswith("baixo"))
    checar("faixa 35% e moderado", atrito.faixa_de(0.35).startswith("moderado"))
    checar("faixa 60% e alto", atrito.faixa_de(0.60).startswith("alto"))
    checar("faixa 96% e critico", atrito.faixa_de(0.96).startswith("critico"))

    # 4) N* simulado bate com a formula fechada
    p = simulacao.PADROES
    est = simulacao.n_estrela(p["ganho_por_conexao"], p["custo_coordenacao"], p["atrito_base"], p["crescimento_atrito"])
    # N* = (g/k - a) / (2c) com a e c em fracao
    esperado = (p["ganho_por_conexao"] / p["custo_coordenacao"] - p["atrito_base"] / 100) / (2 * p["crescimento_atrito"] / 100)
    checar("N* simulado = formula fechada", abs(est - esperado) < 0.2, "%s vs %s" % (est, esperado))

    # 5) simulacao sempre marcada SIMULADO
    checar("expansao marcada SIMULADO", simulacao.expansao()["estado"] == nucleo.SIMULADO)
    checar("entrada e saida marcada SIMULADO", simulacao.entrada_saida("automatizar")["estado"] == nucleo.SIMULADO)

    # 6) dTo cai quando o atrito cresce (com N grande)
    d60 = simulacao.delta_to(60, p["ganho_por_conexao"], p["custo_coordenacao"], p["atrito_base"], p["crescimento_atrito"])
    d0 = simulacao.delta_to(0, p["ganho_por_conexao"], p["custo_coordenacao"], p["atrito_base"], p["crescimento_atrito"])
    checar("dTo cai com N grande", d60 < d0, "%s vs %s" % (d60, d0))

    print("---")
    print("%d teste(s) com falha" % len(FALHAS))
    return 1 if FALHAS else 0


if __name__ == "__main__":
    sys.exit(main())

"""Nucleo do motor: banco SQLite e escrita de registros com estado de verificacao.

Regra do projeto: nada entra sem dizer de onde veio (origem) e em que estado
epistemologico esta (medido, nao_verificado, hipotese, simulado).
"""
import json
import os
import sqlite3
from datetime import datetime, timezone

RAIZ = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
BANCO = os.path.join(RAIZ, "a3-autonomia", "dados", "a3.db")
ESQUEMA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "schema.sql")

MEDIDO = "medido"
NAO_VERIFICADO = "nao_verificado"
HIPOTESE = "hipotese"
SIMULADO = "simulado"
ESTADOS = (MEDIDO, NAO_VERIFICADO, HIPOTESE, SIMULADO)


def agora():
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def abrir(caminho=None):
    caminho = caminho or BANCO
    os.makedirs(os.path.dirname(caminho), exist_ok=True)
    con = sqlite3.connect(caminho)
    con.row_factory = sqlite3.Row
    with open(ESQUEMA, encoding="utf-8") as f:
        con.executescript(f.read())
    return con


def limpar(con, tabela):
    con.execute("DELETE FROM %s" % tabela)


def gravar(con, tabela, registro):
    estado = registro.get("estado")
    if estado not in ESTADOS:
        raise ValueError("estado invalido em %s: %r" % (tabela, estado))
    if not registro.get("origem"):
        raise ValueError("registro sem origem em %s: %r" % (tabela, registro))
    colunas = ", ".join(registro.keys())
    marcas = ", ".join("?" for _ in registro)
    con.execute("INSERT OR REPLACE INTO %s (%s) VALUES (%s)" % (tabela, colunas, marcas),
                list(registro.values()))


def ler_json(caminho, padrao=None):
    try:
        with open(caminho, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return padrao


def metricas(con):
    return {r["nome"]: {"valor": r["valor"], "unidade": r["unidade"], "estado": r["estado"],
                        "janela": r["janela"], "origem": r["origem"], "medido_em": r["medido_em"]}
            for r in con.execute("SELECT * FROM metrics")}


def gravar_metrica(con, nome, valor, unidade, estado, origem, janela=None, medido_em=None):
    gravar(con, "metrics", {
        "id": "metrica-%s" % nome, "nome": nome, "valor": valor, "unidade": unidade,
        "janela": janela, "estado": estado, "origem": origem, "medido_em": medido_em or agora(),
    })

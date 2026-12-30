#!/usr/bin/env python3
"""Roda o motor inteiro: alimenta o banco com o que e medido, calcula e grava o relatorio.

Uso:  python3 a3-autonomia/build.py
Saida: a3-autonomia/dados/a3.db (SQLite, 12 tabelas) e a3-autonomia/dados/relatorio.json
"""
import json
import os
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(AQUI, "backend", "database"))
sys.path.insert(0, os.path.join(AQUI, "backend", "engines"))

import nucleo          # noqa: E402
import fontes          # noqa: E402
import tempos          # noqa: E402
import atrito          # noqa: E402
import conexoes        # noqa: E402
import otimizacao      # noqa: E402
import economia        # noqa: E402

RELATORIO = os.path.join(AQUI, "dados", "relatorio.json")
API = os.path.join(nucleo.RAIZ, "api")

# Cada arquivo diz na propria cara que nao e servidor: o Pages e estatico e nao
# recebe POST. Os GET sao estes arquivos; os POST sao issue (pedido) e
# workflow_dispatch (execucao).
AVISO_API = ("arquivo estatico gerado pelo workflow do repositorio; nao e servidor. "
             "GET = este arquivo; POST = abrir issue (pedido) ou disparar workflow (execucao)")


def _envelope(nome, corpo, estado, origem, gerado_em):
    return {"recurso": nome, "gerado_em": gerado_em, "nao_e_servidor": AVISO_API,
            "estado": estado, "origem": origem, "dados": corpo}


def escrever_api(r):
    os.makedirs(API, exist_ok=True)
    quando = r["gerado_em"]
    arquivos = {
        "tempos.json": _envelope("/api/tempos.json",
                                 {k: v for k, v in r["tempos"].items()},
                                 "misto (cada bloco traz o proprio selo)", "app/tempos.json", quando),
        "atrito.json": _envelope("/api/atrito.json", r["atrito"], r["atrito"]["estado"],
                                 "app/tempos.json", quando),
        "conexoes.json": _envelope("/api/conexoes.json", r["conexoes"], r["conexoes"]["estado"],
                                   "tabela connections", quando),
        "ciclos.json": _envelope("/api/ciclos.json",
                                 {"ciclos": r["tempos"]["Tr"]["por_ciclo"], "f": r["atrito"]["por_ciclo"]},
                                 "medido" if r["tempos"]["Tr"]["por_ciclo"] else "nao_verificado",
                                 "app/tempos.json", quando),
        "receita.json": _envelope("/api/receita.json",
                                  {"receita_comprovada_brl": r["economia"]["receita_comprovada_brl"],
                                   "lancamentos": r["economia"]["receita_lancamentos"],
                                   "custo_dinheiro_brl": r["economia"]["custo_dinheiro_brl"],
                                   "margem_brl": r["economia"]["margem_brl"],
                                   "autonomia": r["economia"]["autonomia"],
                                   "motivos": {"margem": r["economia"]["margem_motivo"],
                                               "autonomia": r["economia"]["autonomia_motivo"]}},
                                  "nao_verificado" if r["economia"]["receita_comprovada_brl"] is None else "medido",
                                  "tabela revenue", quando),
        "ponto-otimo.json": _envelope("/api/ponto-otimo.json", r["otimizacao"],
                                      r["otimizacao"]["estado"], "motor de otimizacao", quando),
    }
    for nome, corpo in arquivos.items():
        with open(os.path.join(API, nome), "w", encoding="utf-8") as f:
            json.dump(corpo, f, ensure_ascii=False, indent=1, sort_keys=True)
    return sorted(arquivos)


def main():
    con = nucleo.abrir()
    contagem = fontes.rodar(con)

    r = {
        "gerado_em": nucleo.agora(),
        "fontes": contagem,
        # atrito antes dos tempos: o motor de tempos usa f_i para calcular Tg
        "atrito": atrito.rodar(con),
        "tempos": tempos.rodar(con),
        "conexoes": conexoes.rodar(con),
        "otimizacao": otimizacao.rodar(con),
        "economia": economia.rodar(con),
    }

    # metricas agregadas, com estado
    t = r["tempos"]
    nucleo.limpar(con, "metrics")
    nucleo.gravar_metrica(con, "Tr_mediana_24h", t["Tr"]["por_periodo_24h"]["mediana_min"], "min",
                          t["Tr"]["estado"], "app/tempos.json", "24h", t["Tr"]["por_periodo_24h"].get("medido_em"))
    nucleo.gravar_metrica(con, "tempo_maquina_24h", t["tempo_maquina"]["minutos_24h"], "min",
                          t["tempo_maquina"]["estado"], "app/tempos.json:tempo_gasto", "24h",
                          t["tempo_maquina"].get("medido_em"))
    nucleo.gravar_metrica(con, "tempo_sistema_ciclos", t["tempo_sistema_ciclos"]["minutos"], "min",
                          t["tempo_sistema_ciclos"]["estado"], "app/tempos.json (ciclos e atrito)", "todos os ciclos", None)
    nucleo.gravar_metrica(con, "tempo_humano", None, "min", nucleo.NAO_VERIFICADO,
                          "sem registro de horas humanas por ciclo", "todos os ciclos", None)
    nucleo.gravar_metrica(con, "To_residuo_parametro", t["To"]["residuo_tempo_disponivel"]["minutos"], "min",
                          nucleo.NAO_VERIFICADO, "parametro tempo disponivel 12 h/dia", "24h", None)
    nucleo.gravar_metrica(con, "To_sustentado_sozinho", t["To"]["tempo_que_se_sustenta_sozinho"]["minutos"], "min",
                          nucleo.MEDIDO, "sem conexao ativa registrada", "agora", None)
    nucleo.gravar_metrica(con, "f_medio", r["atrito"]["f_medio"], "fracao", r["atrito"]["estado"],
                          "app/tempos.json", "todos os ciclos", None)
    nucleo.gravar_metrica(con, "N_conexoes_ativas", r["conexoes"]["ativas"], "conexoes",
                          r["conexoes"]["estado"], "tabela connections", "agora", None)
    nucleo.gravar_metrica(con, "N_estrela", r["otimizacao"]["n_estrela"], "conexoes",
                          r["otimizacao"]["estado"], "motor de otimizacao", "agora", None)
    nucleo.gravar_metrica(con, "receita_comprovada", r["economia"]["receita_comprovada_brl"], "BRL",
                          nucleo.MEDIDO if r["economia"]["receita_comprovada_brl"] is not None else nucleo.NAO_VERIFICADO,
                          "tabela revenue", "total", None)
    nucleo.gravar_metrica(con, "produtividade", r["economia"]["produtividade_pecas_por_hora_maquina"],
                          "pecas/h de maquina", r["economia"]["estado"], "app/video/videos.json + tempo_gasto",
                          "24h", t["tempo_maquina"].get("medido_em"))
    nucleo.gravar_metrica(con, "autonomia", r["economia"]["autonomia"], "BRL por hora humana",
                          nucleo.NAO_VERIFICADO, "sem receita comprovada", "total", None)
    con.commit()
    r["metricas"] = nucleo.metricas(con)

    # retrato do banco: quantas linhas em cada uma das 12 tabelas
    tabelas = [x[0] for x in con.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name")]
    r["banco"] = {t: con.execute("SELECT COUNT(*) AS n FROM %s" % t).fetchone()["n"] for t in tabelas}
    r["banco"]["tabelas"] = len(tabelas)

    os.makedirs(os.path.dirname(RELATORIO), exist_ok=True)
    with open(RELATORIO, "w", encoding="utf-8") as f:
        json.dump(r, f, ensure_ascii=False, indent=1, sort_keys=True)

    api = escrever_api(r)
    print("api estatica: %s" % ", ".join(api))

    print("banco: %d tabelas, %s" % (len(tabelas), ", ".join("%s=%d" % (k, v) for k, v in r["banco"].items() if k != "tabelas")))
    print("Tr mediana 24h: %s min (%d ciclo[s]) | maquina 24h: %s min | sistema nos ciclos: %s min | humano: n/d" % (
        t["Tr"]["por_periodo_24h"]["mediana_min"], t["Tr"]["por_periodo_24h"]["n"],
        t["tempo_maquina"]["minutos_24h"], t["tempo_sistema_ciclos"]["minutos"]))
    print("To: residuo do parametro %s min (nao medido) | sustentado sozinho %s min (medido)" % (
        t["To"]["residuo_tempo_disponivel"]["minutos"], t["To"]["tempo_que_se_sustenta_sozinho"]["minutos"]))
    print("atrito f medio: %s (%s)" % (r["atrito"]["f_medio"], r["atrito"]["estado"]))
    print("conexoes ativas: %s (%s)" % (r["conexoes"]["ativas"], r["conexoes"]["estado"]))
    print("N*: %s (%s) %s" % (r["otimizacao"]["n_estrela"], r["otimizacao"]["estado"], r["otimizacao"]["motivo"] or ""))
    print("produtividade: %s pecas/h de maquina | autonomia: %s (%s)" % (
        r["economia"]["produtividade_pecas_por_hora_maquina"], r["economia"]["autonomia"], r["economia"]["autonomia_motivo"][:60]))


if __name__ == "__main__":
    main()

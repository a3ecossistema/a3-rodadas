"""Motor de economia: receita, custo, margem, produtividade, autonomia e eficiencia.

Autonomia = resultado economico comprovado / tempo humano consumido.
Hoje o numerador e zero porque nao ha receita comprovada: o motor devolve None
com o motivo, nao um numero bonito.
"""
import os

import nucleo


def rodar(con):
    receita = con.execute("SELECT COUNT(*) AS n, SUM(valor_brl) AS total FROM revenue WHERE comprovado=1").fetchone()
    pecas = con.execute("SELECT COUNT(*) AS n FROM events WHERE tipo='peca'").fetchone()["n"]
    tg = con.execute("SELECT minutos FROM time_logs WHERE tipo='Tg'").fetchone()
    minutos_maquina = tg["minutos"] if tg else None
    prod_coord = con.execute(
        "SELECT SUM(producao_min) AS p, SUM(coordenacao_min) AS c FROM cycles").fetchone()

    # pecas da MESMA janela do tempo de maquina (nao o acervo inteiro):
    # dividir 38 pecas acumuladas pelos minutos das ultimas 24 h inflaria o numero
    tempos = nucleo.ler_json(os.path.join(nucleo.RAIZ, "app", "tempos.json"), {"medicoes": []})
    ultima = (tempos.get("medicoes") or [{}])[-1]
    gasto = ultima.get("tempo_gasto") or {}
    pecas_janela = gasto.get("pecas_24h")
    produtividade = None
    if minutos_maquina and pecas_janela is not None:
        produtividade = round(pecas_janela / (minutos_maquina / 60.0), 2)

    eficiencia = None
    if prod_coord["p"] is not None and prod_coord["c"] is not None and (prod_coord["p"] + prod_coord["c"]) > 0:
        eficiencia = round(prod_coord["p"] / (prod_coord["p"] + prod_coord["c"]), 3)

    return {
        "receita_comprovada_brl": round(receita["total"], 2) if receita["n"] else None,
        "receita_lancamentos": receita["n"],
        "custo_dinheiro_brl": 0.0,
        "custo_dinheiro_estado": nucleo.MEDIDO,
        "custo_dinheiro_motivo": "nenhum gasto autorizado: execucao no plano gratuito do GitHub",
        "margem_brl": None,
        "margem_motivo": "sem receita comprovada, margem nao existe",
        "produtividade_pecas_por_hora_maquina": produtividade,
        "produtividade_rotulo": "pecas publicadas na janela por hora de maquina (medido)",
        "minutos_maquina_24h": minutos_maquina,
        "pecas_registradas": pecas,
        "pecas_na_janela": pecas_janela,
        "eficiencia_maquina_producao_sobre_coordenacao": eficiencia,
        "eficiencia_por_hora_humana": None,
        "eficiencia_por_hora_humana_estado": nucleo.NAO_VERIFICADO,
        "eficiencia_por_hora_humana_selo": "NAO VERIFICADO",
        "eficiencia_por_hora_humana_motivo": "sem registro de horas humanas por ciclo: eficiencia por hora humana nao existe ainda",
        "autonomia": None,
        "autonomia_motivo": "resultado economico comprovado dividido por tempo humano: numerador zero (sem receita) e denominador sem registro de horas humanas",
        "estado": nucleo.MEDIDO if produtividade is not None else nucleo.NAO_VERIFICADO,
        "origem": "app/tempos.json, app/video/videos.json, tabela revenue",
    }

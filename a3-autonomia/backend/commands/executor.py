"""Executa a intencao do console contra os dados medidos e os motores.

Regra: consulta responde com dado medido ou diz que nao ha dado; simulacao
responde com selo SIMULADO e a hipotese escrita. Nunca uma coisa pela outra.
"""
import os
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(AQUI, "..", "database"))
sys.path.insert(0, os.path.join(AQUI, "..", "engines"))

import nucleo          # noqa: E402
import simulacao       # noqa: E402

MEDIDO = "MEDIDO"
NAO_VERIFICADO = "NAO VERIFICADO"
SIMULADO = "SIMULADO"
SEM_DADO = "SEM DADO SUFICIENTE"


def _relatorio():
    return nucleo.ler_json(os.path.join(nucleo.RAIZ, "a3-autonomia", "dados", "relatorio.json"), {})


def executar(intencao, params=None):
    r = _relatorio()
    t = r.get("tempos") or {}
    i = intencao.get("intencao")

    if i == "tempo_gasto":
        maq = t.get("tempo_maquina") or {}
        sis = t.get("tempo_sistema_ciclos") or {}
        hum = t.get("tempo_humano") or {}
        return {"selo": MEDIDO, "texto": "tempo de maquina: %s min em 24 h; tempo do sistema nos ciclos: %s min; tempo humano: n/d (%s)" % (
            maq.get("minutos_24h"), sis.get("minutos"), hum.get("motivo"))}

    if i == "tempo_organico":
        to = t.get("To") or {}
        res = to.get("residuo_tempo_disponivel") or {}
        sus = to.get("tempo_que_se_sustenta_sozinho") or {}
        return {"selo": "DUAS LEITURAS", "texto": "residuo do tempo disponivel: %s min (derivado do parametro, nao medido); tempo que se sustenta sozinho: %s min (medido: %s)" % (
            res.get("minutos"), sus.get("minutos"), sus.get("motivo"))}

    if i == "p95":
        tr = (t.get("Tr") or {}).get("por_periodo_24h") or {}
        return {"selo": MEDIDO, "texto": "p95 dos ciclos: %s min; mediana %s min em %s ciclo(s)" % (
            tr.get("p95_min"), tr.get("mediana_min"), tr.get("n"))}

    if i == "ponto_otimo":
        sim = simulacao.expansao(params)
        return {"selo": SIMULADO, "texto": "N* simulado: %s conexoes; parametros %s. SIMULADO: nao e o otimo medido" % (
            sim["N_otimo_simulado"], sim["parametros"])}

    if i == "simular_conexoes":
        p = dict(simulacao.PADROES)
        p.update(params or {})
        n = intencao.get("numero") or 10
        antes = simulacao.delta_to(p["conexoes_atuais"], p["ganho_por_conexao"], p["custo_coordenacao"], p["atrito_base"], p["crescimento_atrito"])
        depois = simulacao.delta_to(p["conexoes_atuais"] + n, p["ganho_por_conexao"], p["custo_coordenacao"], p["atrito_base"], p["crescimento_atrito"])
        return {"selo": SIMULADO, "texto": "%d conexoes novas: dTo %s -> %s (variacao %s). hipotese: cada conexao soma ganho e paga atrito crescente" % (
            n, antes, depois, round(depois - antes, 3))}

    if i == "automatizar":
        a = simulacao.entrada_saida("automatizar", params)
        b = simulacao.entrada_saida("substituir_humano", params)
        return {"selo": SIMULADO, "texto": "automatizar: variacao %s; substituir humano por software: variacao %s. hipoteses: %s; %s" % (
            a["variacao"], b["variacao"], a["hipotese"], b["hipotese"])}

    if i == "reduzir_atrito":
        a = simulacao.entrada_saida("reduzir_espera", params)
        return {"selo": SIMULADO, "texto": "reduzir atrito: dTo %s -> %s (variacao %s). hipotese: %s" % (
            a["delta_To_antes"], a["delta_To_depois"], a["variacao"], a["hipotese"])}

    if i == "atualizar":
        return {"selo": "ACAO", "texto": "indicadores relidos do relatorio publicado; no navegador isso recarrega os arquivos da API"}

    if i == "relatorio":
        return {"selo": "ACAO", "texto": "relatorio do motor: a3-autonomia/dados/relatorio.json no repositorio"}

    if i in ("conexao_que_consome", "dinheiro", "software_intervencao", "retirar_conexao"):
        alvo = {"conexao_que_consome": "conexao que consome mais tempo", "dinheiro": "dinheiro gerado",
                "software_intervencao": "software que exige mais intervencao humana",
                "retirar_conexao": "retirada de conexao especifica"}[i]
        return {"selo": SEM_DADO, "texto": "%s: nao existe registro medido para responder; o sistema nao estima no lugar do dado" % alvo}

    return {"selo": "NAO ENTENDI", "texto": "comando fora da lista do spec"}

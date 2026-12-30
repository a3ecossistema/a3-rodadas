"""Interpretador deterministico dos comandos do console (spec 4).

Sem modelo de linguagem: casa palavras-chave e devolve a intencao. A resposta
sempre carrega o selo do que ela e: MEDIDO, NAO VERIFICADO, SIMULADO ou
SEM DADO SUFICIENTE.
"""
import re

INTENCOES = [
    ("tempo_gasto", r"tempo gasto|quanto tempo.*gast"),
    ("tempo_organico", r"org[aâ]nic"),
    ("p95", r"p95"),
    ("conexao_que_consome", r"conex(?:a|ã)o.*consome|consome mais tempo"),
    ("dinheiro", r"dinheiro|receita|fatur"),
    ("software_intervencao", r"software|interven(?:c|ç)(?:a|ã)o humana"),
    ("simular_conexoes", r"simule.*conex"),
    ("reduzir_atrito", r"atrito"),
    ("retirar_conexao", r"retirada|retirar|remover.*conex"),
    ("automatizar", r"automa"),
    ("ponto_otimo", r"ponto [oó]timo|[oó]timo"),
    ("atualizar", r"atualiz"),
    ("relatorio", r"relat"),
]


def interpretar(texto):
    c = (texto or "").strip().lower()
    for intencao, padrao in INTENCOES:
        if re.search(padrao, c):
            numero = None
            if intencao == "simular_conexoes":
                m = re.search(r"(\d+)", c)
                numero = int(m.group(1)) if m else 10
            return {"intencao": intencao, "texto": texto, "numero": numero}
    return {"intencao": "desconhecida", "texto": texto, "numero": None}

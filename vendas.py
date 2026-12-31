#!/usr/bin/env python3
"""Le as issues de registro de venda e guarda valor e estado em app/vendas.json.

A issue e registro interno: nao vai para cliente nenhum. O valor e digitado por
quem monta a proposta e chega aqui do jeito que foi digitado, sem sugestao.
Sem issue, o estado local da pagina nao entra nesta conta.
"""
import datetime as dt
import json
import os
import re
import urllib.request

REPO = os.environ.get("GITHUB_REPOSITORY", "a3ecossistema/a3-rodadas")
TOKEN = os.environ.get("GITHUB_TOKEN", "")
SAIDA = "app/vendas.json"
MARCA = "<!-- a3-registro -->"
FIM_MARCA = "<!-- /a3-registro -->"
ESTADOS = ("gerada", "enviada", "aceita", "recusada")


def agora():
    return dt.datetime.now(dt.timezone.utc)


def api(caminho):
    url = "https://api.github.com" + caminho
    pedido = urllib.request.Request(url, headers={
        "Accept": "application/vnd.github+json",
        "Authorization": "Bearer " + TOKEN if TOKEN else "",
        "User-Agent": "a3-vendas",
    })
    with urllib.request.urlopen(pedido, timeout=45) as r:
        return json.loads(r.read().decode("utf-8"))


def issues():
    saida = []
    pagina = 1
    while pagina <= 10:
        lote = api("/repos/%s/issues?state=all&per_page=100&page=%d" % (REPO, pagina))
        if not lote:
            break
        saida.extend([i for i in lote if "pull_request" not in i])
        if len(lote) < 100:
            break
        pagina += 1
    return saida


def campos_do_corpo(corpo):
    if not corpo or MARCA not in corpo:
        return None
    trecho = corpo.split(MARCA, 1)[1]
    if FIM_MARCA in trecho:
        trecho = trecho.split(FIM_MARCA, 1)[0]
    dados = {}
    for linha in trecho.splitlines():
        if ":" in linha:
            chave, valor = linha.split(":", 1)
            dados[chave.strip().lower()] = valor.strip()
    if not dados.get("peca"):
        return None
    return dados


def numero_do_valor(texto):
    if not texto:
        return None
    limpo = re.sub(r"[^\d,.]", "", texto)
    if not limpo:
        return None
    if "," in limpo and "." in limpo:
        limpo = limpo.replace(".", "").replace(",", ".")
    elif "," in limpo:
        limpo = limpo.replace(",", ".")
    try:
        return float(limpo)
    except ValueError:
        return None


def main():
    registros = []
    for i in issues():
        dados = campos_do_corpo(i.get("body"))
        if not dados:
            continue
        estado = (dados.get("estado") or "").strip().lower()
        registros.append({
            "issue": i.get("number"),
            "url": i.get("html_url"),
            "titulo": i.get("title"),
            "peca": dados.get("peca"),
            "valor_texto": dados.get("valor") or "",
            "valor": numero_do_valor(dados.get("valor")),
            "estado": estado if estado in ESTADOS else None,
            "hora": dados.get("hora") or i.get("created_at"),
            "criada_em": i.get("created_at"),
        })
    registros.sort(key=lambda r: (r.get("hora") or "", r.get("issue") or 0))

    por_peca = {}
    for r in registros:
        atual = por_peca.setdefault(r["peca"], {"valor": None, "valor_texto": "", "estado": None,
                                                "hora": None, "issue": None, "historico": 0})
        atual["historico"] += 1
        if r["valor"] is not None:
            atual["valor"] = r["valor"]
            atual["valor_texto"] = r["valor_texto"]
        if r["estado"]:
            atual["estado"] = r["estado"]
        atual["hora"] = r["hora"]
        atual["issue"] = r["issue"]

    contagem = {
        "pecas_com_valor": sum(1 for p in por_peca.values() if p["valor"] is not None),
        "por_estado": {e: sum(1 for p in por_peca.values() if p["estado"] == e) for e in ESTADOS},
        "registros": len(registros),
    }

    saida = {
        "gerado_em": agora().isoformat(),
        "regra": "cada registro vem de uma issue com o bloco a3-registro; o valor e o que foi digitado, sem sugestao; o estado mais recente vale por peça; sem issue, nada entra aqui",
        "contagem": contagem,
        "por_peca": por_peca,
        "registros": registros,
    }
    with open(SAIDA, "w", encoding="utf-8") as f:
        json.dump(saida, f, ensure_ascii=False, indent=1)
    print("vendas: %d registros, %d peças com valor, estados %s" % (
        len(registros), contagem["pecas_com_valor"], contagem["por_estado"]))


if __name__ == "__main__":
    main()

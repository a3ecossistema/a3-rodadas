#!/usr/bin/env python3
"""Malha de links internos: quantas paginas publicas nao recebem nenhum link.

Conta link que aponta de uma pagina do site para outra. Pagina sem nenhuma
entrada e orfa: existe, mas so chega por fora (sitemap, busca). O numero e a
lista entram na guarda de qualidade e no fechamento do dia.
"""
import collections
import datetime as dt
import glob
import json
import os
import re

SAIDA = "app/malha.json"
LINK = re.compile(r'href="([^"#?]+)')


def agora():
    return dt.datetime.now(dt.timezone.utc)


def paginas_do_site():
    achadas = {"index.html"}
    for padrao in ("app/*.html", "app/*/*.html"):
        for caminho in glob.glob(padrao):
            achadas.add(caminho.replace("\\", "/"))
    return sorted(achadas)


def normaliza(origem, href):
    if href.startswith(("http", "mailto:", "//", "javascript:", "#")):
        return None
    alvo = os.path.normpath(os.path.join(os.path.dirname(origem), href)).replace("\\", "/")
    if href.endswith("/") or os.path.isdir(alvo):
        alvo = alvo.rstrip("/") + "/index.html"
    return alvo


def main():
    paginas = paginas_do_site()
    conjunto = set(paginas)
    entram = collections.Counter()
    saem = collections.Counter()
    for pagina in paginas:
        try:
            with open(pagina, encoding="utf-8") as f:
                html = f.read()
        except Exception:
            continue
        vistos = set()
        for href in LINK.findall(html):
            alvo = normaliza(pagina, href)
            if alvo and alvo in conjunto and alvo != pagina and alvo not in vistos:
                vistos.add(alvo)
                entram[alvo] += 1
                saem[pagina] += 1

    orfas = []
    for pagina in paginas:
        if entram[pagina] == 0:
            if pagina == "index.html":
                motivo = "é a porta de entrada do site; não recebe link de dentro, recebe de fora"
            elif pagina.endswith("/index.html"):
                motivo = "índice de seção: só é alcançado por link direto ou pelo sitemap"
            else:
                motivo = "nenhuma página do site aponta para ela"
            orfas.append({"pagina": pagina, "motivo": motivo})

    saida = {
        "gerado_em": agora().isoformat(),
        "regra": "página pública sem nenhum link interno apontando para ela é órfã; link de fora (sitemap, busca) não conta",
        "paginas": len(paginas),
        "com_link_de_entrada": len(paginas) - len(orfas),
        "orfas_total": len(orfas),
        "orfas": orfas,
        "links_internos": sum(saem.values()),
    }
    with open(SAIDA, "w", encoding="utf-8") as f:
        json.dump(saida, f, ensure_ascii=False, indent=1)
    print("malha: %d páginas, %d órfãs (%s)" % (
        len(paginas), len(orfas), ", ".join(o["pagina"] for o in orfas[:6])))


if __name__ == "__main__":
    main()

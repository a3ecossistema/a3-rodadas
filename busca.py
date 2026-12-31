#!/usr/bin/env python3
"""Índice da busca interna do site.

Monta app/busca.json a partir do que está publicado: posts do blog, células
ramo x cidade, páginas de ramo e as páginas principais do app. Nada sai do
site: a busca roda no navegador, no próprio arquivo, sem serviço e sem API.

A página app/busca.html é a única que lê esse índice. Ela fica fora do sitemap
e com noindex, porque busca não é conteúdo.
"""
import glob
import importlib.util
import json
import os
import re
import unicodedata

SAIDA = "app/busca.json"
BASE = "https://a3ecossistema.github.io/a3-rodadas/"


def limpar(texto):
    texto = re.sub(r"<[^>]+>", " ", str(texto or ""))
    return re.sub(r"\s+", " ", texto).strip()


def sem_acento(texto):
    return "".join(c for c in unicodedata.normalize("NFD", str(texto))
                   if unicodedata.category(c) != "Mn").lower()


def titulo_de(arquivo):
    try:
        with open(arquivo, encoding="utf-8") as f:
            h = f.read()
    except Exception:
        return None, None
    m = re.search(r"<title>([^<]{3,120})</title>", h, re.I)
    d = re.search(r'<meta name="description" content="([^"]{0,300})"', h, re.I)
    return (limpar(m.group(1)) if m else None), (limpar(d.group(1)) if d else None)


def fichas():
    try:
        spec = importlib.util.spec_from_file_location("expandir", "expandir.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod.RAMOS
    except Exception:
        return {}


def documentos():
    docs = []
    ramos = fichas()

    # posts do blog
    try:
        with open("app/blog-posts.json", encoding="utf-8") as f:
            bruto = json.load(f)
        posts = bruto.get("posts", bruto) if isinstance(bruto, dict) else bruto
    except Exception:
        posts = []
    for p in posts:
        docs.append({
            "t": limpar(p.get("titulo")),
            "u": p.get("url") or (BASE + "app/blog/%s.html" % p.get("slug", "")),
            "r": limpar(p.get("resumo"))[:240],
            "k": "post blog " + limpar(p.get("slug", "")).replace("-", " "),
        })

    # células ramo x cidade, com as perguntas do guia no texto indexado
    try:
        with open("app/cidades/celulas.json", encoding="utf-8") as f:
            celulas = json.load(f).get("celulas", [])
    except Exception:
        celulas = []
    for c in celulas:
        ramo, cidade = c.get("ramo"), c.get("cidade")
        ficha = ramos.get(ramo, {})
        perguntas = " ".join("%s %s" % (q, r) for q, r in ficha.get("perguntas", []))
        docs.append({
            "t": "%s em %s" % (ficha.get("nome", ramo), cidade),
            "u": (c.get("página") or {}).get("url") or "",
            "r": limpar(ficha.get("abertura", "")).replace("{cidade}", cidade)[:240],
            "k": "guia celula %s %s %s" % (ramo, cidade, limpar(perguntas)),
        })

    # páginas de ramo
    for arquivo in sorted(glob.glob("app/segmentos/*.html")):
        nome = os.path.basename(arquivo)
        if nome == "index.html":
            continue
        t, d = titulo_de(arquivo)
        if not t:
            continue
        docs.append({"t": t, "u": BASE + arquivo, "r": d or "",
                     "k": "ramo segmento " + nome.replace(".html", "")})

    # páginas principais do app
    for arquivo, rotulo in [
        ("app/painel.html", "painel das oito etapas"),
        ("app/estado.html", "oito etapas do negócio"),
        ("app/galeria.html", "galeria de peças"),
        ("app/blog.html", "blog, todos os posts"),
        ("app/cidades/index.html", "células por ramo e cidade"),
        ("app/segmentos/index.html", "peças por ramo"),
        ("app/qualidade.html", "qualidade do que está publicado"),
        ("app/malha.html", "malha de links internos"),
        ("app/espera.html", "o que espera você"),
        ("app/fechamento.html", "fechamento do dia"),
        ("app/producao.html", "produção das peças"),
        ("app/instagram.html", "aba do instagram"),
    ]:
        if not os.path.exists(arquivo):
            continue
        t, d = titulo_de(arquivo)
        if not t:
            continue
        docs.append({"t": t, "u": BASE + arquivo, "r": d or "", "k": "app " + rotulo})

    vistos = set()
    limpos = []
    for d in docs:
        if not d["u"] or not d["t"] or d["u"] in vistos:
            continue
        vistos.add(d["u"])
        d["b"] = sem_acento(" ".join([d["t"], d["r"], d["k"]]))
        limpos.append(d)
    return limpos


def main():
    docs = documentos()
    with open(SAIDA, "w", encoding="utf-8") as f:
        json.dump({"total": len(docs), "docs": docs}, f, ensure_ascii=False, separators=(",", ":"))
    print("busca: %d documentos indexados em %s (%d KB)"
          % (len(docs), SAIDA, os.path.getsize(SAIDA) // 1024))


if __name__ == "__main__":
    main()

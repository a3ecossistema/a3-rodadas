#!/usr/bin/env python3
"""Galeria das peças de guia: uma peça curta por célula (ramo x cidade).

Lê o registro das células, o registro dos vídeos e as fichas do expandir.py e
escreve app/guias.html com a peça, a primeira pergunta do guia e o caminho para
a página da célula e para o pedido. Sem negócio por trás: peça de guia.
"""
import html
import importlib.util
import json
import os
import re
import unicodedata
from urllib.parse import quote

SAIDA = "app/guias.html"
BASE = "https://a3ecossistema.github.io/a3-rodadas/"


def esc(t):
    return html.escape(str(t or ""), quote=True)


def fichas():
    try:
        spec = importlib.util.spec_from_file_location("expandir", "expandir.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod.RAMOS
    except Exception:
        return {}


def pecas():
    try:
        with open("app/video/videos.json", encoding="utf-8") as f:
            videos = json.load(f).get("videos", [])
    except Exception:
        return {}
    saida = {}
    for v in videos:
        if v.get("tipo") == "guia-12s" and v.get("formato") == "vertical":
            entrada = v.get("entrada") or {}
            chave = (str(entrada.get("cidade") or "").strip().lower(), str(entrada.get("nome") or ""))
            saida[v["id"]] = v
    return saida


def id_da_peca(nome_ramo, cidade):
    """Mesmo id que o promo/build.mjs gera: promo-<slug do nome da peça>."""
    texto = "Guia A3 · %s em %s" % (nome_ramo, cidade)
    t = "".join(c for c in unicodedata.normalize("NFD", texto.lower())
                if unicodedata.category(c) != "Mn")
    t = re.sub(r"[^a-z0-9]+", "-", t).strip("-")[:48]
    return "promo-" + t


def main():
    ramos = fichas()
    videos = pecas()
    try:
        with open("app/cidades/celulas.json", encoding="utf-8") as f:
            celulas = json.load(f).get("celulas", [])
    except Exception:
        celulas = []

    cartoes = []
    com_peca = 0
    for c in sorted(celulas, key=lambda x: (x.get("ramo", ""), x.get("cidade", ""))):
        ramo, cidade = c.get("ramo"), c.get("cidade")
        ficha = ramos.get(ramo, {})
        if not ficha:
            continue
        ident = id_da_peca(ficha.get("nome"), cidade)
        v = videos.get(ident)
        pergunta = ficha.get("perguntas", [["", ""]])[0][0]
        pagina = (c.get("página") or {}).get("url") or ""
        pedido = "../pedido.html?ramo=%s&cidade=%s" % (ramo, quote(cidade))
        if v:
            com_peca += 1
        cartoes.append("""<article>
  <h2>%s em %s</h2>
  <p class=pergunta>%s</p>
  %s
  <p class=acoes><a href="%s">abrir o guia da célula</a> · <a href="%s">pedir uma peça</a></p>
</article>""" % (
            esc(ficha.get("nome")), esc(cidade), esc(pergunta),
            ("""<video controls preload=none poster="%s" width="270" height="480">
    <source src="%s" type="video/mp4">
    Seu navegador não abriu o vídeo. <a href="%s">baixar a peça</a>.
  </video>""" % (esc(v.get("poster")), esc(v.get("arquivo")), esc(v.get("arquivo"))))
            if v else '<p class=sem>peça ainda não renderizada para esta célula</p>',
            esc(pagina), esc(pedido)))

    pagina = """<!doctype html>
<html lang=pt-BR>
<head>
<meta charset=utf-8>
<meta name=viewport content="width=device-width,initial-scale=1">
<title>Peças de guia por célula · A3</title>
<meta name="description" content="Uma peça curta de vídeo por célula ramo × cidade, montada com a primeira pergunta do guia. Peça de guia do A3, sem negócio por trás.">
<link rel="canonical" href="%sguias.html">
<style>
:root{color-scheme:light}
*{box-sizing:border-box}
body{margin:0;background:#faf8f4;color:#16181c;font:16px/1.55 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif}
.wrap{max-width:56rem;margin:0 auto;padding:28px 18px 70px}
.marca{font-size:11px;letter-spacing:.18em;text-transform:uppercase;color:#5d6470}
h1{font-size:24px;line-height:1.25;margin:8px 0 6px}
p.lead{color:#4a5260;font-size:15px;margin:0 0 18px}
.grid{display:grid;gap:14px;grid-template-columns:repeat(auto-fill,minmax(270px,1fr))}
article{background:#fff;border:1px solid #e3ded4;border-radius:14px;padding:12px 14px}
article h2{font-size:16px;margin:0 0 4px}
p.pergunta{font-size:14px;color:#3b414c;margin:0 0 10px}
video{max-width:100%%;height:auto;border-radius:10px;background:#111}
p.acoes{font-size:13px;margin:10px 0 0}
p.acoes a{color:#14532d;text-decoration:none}
p.sem{font-size:13px;color:#8a6d1f;background:#fdf6e7;border:1px solid #efe0bd;border-radius:10px;padding:8px 10px}
footer{margin-top:24px;font-size:12px;color:#5d6470;line-height:1.6}
footer a{color:#14532d}
</style>
</head>
<body>
<div class=wrap>
<div class=marca>A3 · peças de guia</div>
<h1>Uma peça por célula</h1>
<p class=lead>%d células com peça renderizada de %d. Cada peça é do guia do A3, montada com a primeira pergunta do ramo naquela cidade. Não é peça de cliente: não há empresa, preço nem contato de negócio.</p>
<div class=grid>
%s
</div>
<footer>Registro bruto: <a href="video/videos.json">videos.json</a> · <a href="cidades/celulas.json">celulas.json</a> · <a href="index.html">aplicativo</a> · <a href="blog.html">blog</a></footer>
</div></body></html>
""" % (BASE + "app/", com_peca, len(celulas), "\n".join(cartoes))
    with open(SAIDA, "w", encoding="utf-8") as f:
        f.write(pagina)
    print("guias: %d cartões, %d com peça, em %s" % (len(cartoes), com_peca, SAIDA))


if __name__ == "__main__":
    main()

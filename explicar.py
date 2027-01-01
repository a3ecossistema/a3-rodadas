#!/usr/bin/env python3
"""Página "como funciona": a porta de entrada de quem chega pelo guia.

Explica o caminho inteiro sem prometer preço, prazo ou resultado. Os números
são lidos dos próprios registros a cada rodada, nunca digitados.
"""
import json
from datetime import datetime

SAIDA = "app/como-funciona.html"
BASE = "https://a3ecossistema.github.io/a3-rodadas/app/"


def ler(caminho, padrao):
    try:
        with open(caminho, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return padrao


def conta():
    celulas = ler("app/cidades/celulas.json", {}).get("celulas", [])
    bruto = ler("app/blog-posts.json", {})
    posts = bruto.get("posts", bruto) if isinstance(bruto, dict) else bruto
    videos = ler("app/video/videos.json", {}).get("videos", [])
    guias = [v for v in videos if v.get("tipo") == "guia-12s" and v.get("formato") == "vertical"]
    try:
        with open("sitemap.xml", encoding="utf-8") as f:
            urls = f.read().count("<loc>")
    except Exception:
        urls = 0
    # entrega: quantos pedidos foram fechados com peça e quanto tempo levou do pedido à peça
    fila = ler("app/fila.json", {}).get("pedidos", [])
    entregues = [p for p in fila if p.get("estado") == "encerrado" and (p.get("peca") or {}).get("id")]
    minutos = []
    for p in fila:
        peca = p.get("peca") or {}
        try:
            de = datetime.fromisoformat(str(p.get("criado_em")).replace("Z", "+00:00"))
            ate = datetime.fromisoformat(str(peca.get("gerado_em")).replace("Z", "+00:00"))
        except Exception:
            continue
        m = (ate - de).total_seconds() / 60.0
        if m >= 0:
            minutos.append(m)
    minutos.sort()
    mediana = None
    if minutos:
        meio = len(minutos) // 2
        mediana = minutos[meio] if len(minutos) % 2 else (minutos[meio - 1] + minutos[meio]) / 2.0
    return {
        "entregues": len(entregues),
        "mediana": mediana,
        "celulas": len(celulas),
        "ramos": len({c.get("ramo") for c in celulas}),
        "cidades": len({c.get("cidade") for c in celulas}),
        "posts": len(posts),
        "guias": len(guias),
        "urls": urls,
    }


def main():
    n = conta()
    html = """<!doctype html>
<html lang=pt-BR>
<head>
<meta charset=utf-8>
<meta name=viewport content="width=device-width,initial-scale=1">
<title>Como funciona · A3</title>
<meta name="description" content="O caminho do guia ao pedido: o guia de perguntas, a peça de vídeo, o pedido e o que acontece depois. Sem preço e sem prazo prometido.">
<link rel="canonical" href="%(base)scomo-funciona.html">
<style>
:root{color-scheme:light}
*{box-sizing:border-box}
body{margin:0;background:#faf8f4;color:#16181c;font:16px/1.6 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif}
.wrap{max-width:44rem;margin:0 auto;padding:30px 20px 70px}
.marca{font-size:11px;letter-spacing:.18em;text-transform:uppercase;color:#5d6470}
h1{font-size:26px;line-height:1.25;margin:8px 0 12px}
p.lead{font-size:17px;color:#3b414c;margin:0 0 20px}
ol{list-style:none;counter-reset:passo;padding:0;margin:0;display:grid;gap:12px}
li{background:#fff;border:1px solid #e3ded4;border-radius:12px;padding:14px 16px}
li b{display:block;font-size:15px;margin-bottom:4px}
li span{font-size:14px;color:#4a5260}
li a{color:#14532d}
.numeros{display:flex;flex-wrap:wrap;gap:10px;margin:20px 0 6px}
.numeros div{background:#eef4ec;border:1px solid #cfe0cb;border-radius:12px;padding:10px 12px;font-size:13px;color:#2c3a2a}
.numeros b{display:block;font-size:18px;color:#14532d}
.aviso{margin-top:18px;background:#fdf6e7;border:1px solid #efe0bd;border-radius:10px;padding:10px 12px;font-size:13px;color:#5a4a20}
footer{margin-top:26px;font-size:12px;color:#5d6470;line-height:1.6}
footer a{color:#14532d}
</style>
</head>
<body>
<div class=wrap>
<div class=marca>A3 · como funciona</div>
<h1>Do guia ao pedido, sem ninguém no meio</h1>
<p class=lead>O A3 publica guias de perguntas por ramo e cidade, monta uma peça curta de vídeo com a primeira pergunta de cada guia e recebe pedidos pelo próprio site. Tudo o que está aqui é gerado e publicado pelo relógio do repositório, sem edição manual.</p>
<ol>
  <li><b>O guia</b><span>Uma página por ramo e cidade, com as perguntas que mudam o resultado antes de contratar. Sem número inventado sobre a cidade: <a href="cidades/">ver as células</a>.</span></li>
  <li><b>A peça de guia</b><span>Um vídeo curto por célula, montado com a primeira pergunta do guia. É peça do guia, não de cliente: não há empresa, preço nem contato de negócio: <a href="guias.html">ver as peças</a>.</span></li>
  <li><b>O pedido</b><span>Quem quer a peça do próprio negócio abre o formulário já com o ramo e a cidade da página de onde veio, e preenche o resto: <a href="pedido.html">abrir o formulário</a>.</span></li>
  <li><b>O que acontece depois</b><span>O pedido entra na fila do repositório, a rodada do relógio produz a peça e grava a proposta. O estado de cada pedido fica visível em <a href="pedidos.html">pedidos</a> e em <a href="fila-propostas.html">fila de propostas</a>.</span></li>
  <li><b>A peça entregue</b><span>A peça sai pronta e o pedido é fechado. O comprovante de cada pedido mostra a hora do pedido, a da proposta e a da entrega, e a lista pública marca o que já foi entregue: <a href="pedidos.html">ver os pedidos</a>. Até agora: <b>%(entregues)d</b> entregue(s) e %(mediana_txt)s do pedido à peça, medidos no registro.</span></li>
</ol>
<div class=numeros>
  <div><b>%(celulas)d</b>células ramo × cidade</div>
  <div><b>%(ramos)d</b>ramos</div>
  <div><b>%(cidades)d</b>cidades</div>
  <div><b>%(posts)d</b>posts no blog</div>
  <div><b>%(guias)d</b>peças de guia</div>
  <div><b>%(urls)d</b>URLs no sitemap</div>
</div>
<div class=aviso>Sem preço e sem prazo prometido nesta página nem no botão que leva ao formulário. O que a peça custa e quando fica pronta depende do que o pedido pede, e isso é tratado na proposta, não aqui.</div>
<footer>Números lidos dos próprios registros desta rodada: <a href="cidades/celulas.json">celulas.json</a>, <a href="blog-posts.json">blog-posts.json</a>, <a href="video/videos.json">videos.json</a> e <a href="../sitemap.xml">sitemap</a>.
<a href="index.html">aplicativo</a> · <a href="estado.html">oito etapas</a> · <a href="busca.html">busca</a></footer>
</div></body></html>
""" % dict(base=BASE,
                   mediana_txt=("mediana de %d min" % round(n["mediana"])) if n.get("mediana") is not None else "tempo ainda não medido",
                   **n)
    with open(SAIDA, "w", encoding="utf-8") as f:
        f.write(html)
    print("como funciona: %d células, %d peças de guia, %d posts, %d URLs no sitemap"
          % (n["celulas"], n["guias"], n["posts"], n["urls"]))


if __name__ == "__main__":
    main()

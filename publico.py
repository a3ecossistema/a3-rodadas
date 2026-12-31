#!/usr/bin/env python3
"""Metadados de compartilhamento, sitemap.xml e robots.txt do site da A3.

Para cada pagina publica: injeta o bloco marcado <!-- a3-meta --> com descricao,
URL canonica, og: e twitter: (titulo, descricao, imagem). O bloco e reescrito a
cada execucao, entao nao acumula. Depois monta sitemap.xml com lastmod vindo do
proprio commit de cada arquivo e um robots.txt apontando para ele.
"""
import glob
import json
import os
import re
import subprocess
from datetime import datetime, timezone

BASE = "https://a3ecossistema.github.io/a3-rodadas/"
REGISTRO = "app/video/videos.json"

PAGINAS = [
    ("index.html", "", "A3 — Registro de rodadas",
     "Registro das rodadas da A3: o que foi publicado, onde, se abre sem login e o resultado."),
    ("app/index.html", "app/", "A3 · aplicativo",
     "Aplicativo da A3: peças de vídeo para negócios, pedido, galeria e painel das oito etapas."),
    ("app/como-funciona.html", "app/como-funciona.html", "A3 · como funciona",
     "Do guia ao pedido: o guia de perguntas, a peça de vídeo, o pedido e o que acontece depois; sem preço e sem prazo prometido."),
    ("app/guias.html", "app/guias.html", "A3 · peças de guia por célula",
     "Uma peça curta de vídeo por célula ramo × cidade, montada com a primeira pergunta do guia; peça de guia, sem negócio por trás."),
    ("app/galeria.html", "app/galeria.html", "A3 · galeria de peças",
     "Peças de vídeo vertical de dez segundos para negócios de Osasco: nome, cidade, frase falada e contato."),
    ("app/segmentos/index.html", "app/segmentos/", "A3 · peças por ramo",
     "Peças de vídeo por ramo: padaria, barbearia, oficina, sacolão, papelaria e pet shop."),
    ("app/segmentos/padaria.html", "app/segmentos/padaria.html", "Peça de vídeo para padaria · A3",
     "Peça de vídeo vertical de dez segundos para padaria: nome, cidade, frase falada e contato."),
    ("app/segmentos/barbearia.html", "app/segmentos/barbearia.html", "Peça de vídeo para barbearia · A3",
     "Peça de vídeo vertical de dez segundos para barbearia: nome, cidade, frase falada e contato."),
    ("app/segmentos/oficina.html", "app/segmentos/oficina.html", "Peça de vídeo para oficina · A3",
     "Peça de vídeo vertical de dez segundos para oficina mecânica: nome, cidade, frase falada e contato."),
    ("app/segmentos/sacolao.html", "app/segmentos/sacolao.html", "Peça de vídeo para sacolão e mercado · A3",
     "Peça de vídeo vertical de dez segundos para sacolão ou mercado: nome, cidade, frase falada e contato."),
    ("app/segmentos/papelaria.html", "app/segmentos/papelaria.html", "Peça de vídeo para papelaria · A3",
     "Peça de vídeo vertical de dez segundos para papelaria: nome, cidade, frase falada e contato."),
    ("app/segmentos/petshop.html", "app/segmentos/petshop.html", "Peça de vídeo para pet shop · A3",
     "Peça de vídeo vertical de dez segundos para pet shop: nome, cidade, frase falada e contato."),
    ("app/blog.html", "app/blog.html", "A3 · blog, todos os posts",
     "Todos os posts publicados no blog da A3, cada um com a propria URL, lidos do sitemap do blog."),
    ("app/instagram.html", "app/instagram.html", "A3 · instagram",
     "Aba do Instagram da A3: aponta para o perfil publico @a3ecossistema e diz o que o site consegue e nao consegue ler sem login."),
    ("app/console.html", "app/console.html", "A3 · console e simuladores",
     "Console dos três tempos com comandos em texto e simuladores de expansão e de entrada e saída, com SIMULADO separado do medido."),
    ("app/fila-propostas.html", "app/fila-propostas.html", "A3 · fila de propostas",
     "Por pedido: tem peca, tem proposta, tem valor e estado, com o que falta escrito como falta."),
    ("app/push.html", "app/push.html", "A3 · notificações no aparelho",
     "Ativa a notificacao de push neste aparelho: inscricao, estado da permissao e o que fazer se o celular negar."),
    ("app/propostas.html", "app/propostas.html", "A3 · histórico de propostas",
     "Estado de cada proposta preenchido a mao (gerada, enviada por fora, aceita, recusada), com a hora de cada mudanca; registro local do navegador."),
    ("app/proposta.html", "app/proposta.html", "A3 · proposta",
     "Gerador de proposta da A3: monta o documento a partir de um pedido existente, com valor e condicoes preenchidos por voce; nada e enviado por este sistema."),
    ("app/peca.html", "app/peca.html", "A3 · a peça",
     "O que é a peça, o que entra nela, o tempo medido de produção e o que ela não inclui."),
    ("app/pedido.html", "app/pedido.html", "A3 · pedido de peça",
     "Monte o pedido da peça em seis campos e envie pelo GitHub com o texto pronto."),
    ("app/pedidos.html", "app/pedidos.html", "A3 · pedidos",
     "Lista dos pedidos por formulário com duração medida e se a foto e o logo entraram; o contato do pedido não é publicado."),
    ("app/painel.html", "app/painel.html", "A3 · painel",
     "Painel das oito etapas, com as frentes por estado e as últimas publicações."),
    ("app/estado.html", "app/estado.html", "A3 · oito etapas",
     "As oito etapas da A3 e o que está medido em cada uma."),
    ("app/manutencao.html", "app/manutencao.html", "Manutenção A3",
     "Verificação automática de todas as URLs públicas da A3."),
    ("app/consistencia.html", "app/consistencia.html", "Consistência do registro A3",
     "O registro de peças conferido contra os arquivos do repositório."),
    ("app/producao.html", "app/producao.html", "Produção A3",
     "O que a produção de peças fez: peças por dia, por origem e por ramo, com tempo medido."),
    ("app/tempos.html", "app/tempos.html", "Os três tempos · A3",
     "Tempo real, atrito, tempo gasto e tempo orgânico do ciclo do pedido, com o que está medido e o que não está."),
    ("app/fila.html", "app/fila.html", "Fila de pedidos · A3",
     "Os pedidos que chegaram como issue, o que foi pedido e em que ponto cada um está."),
    ("app/blog.html", "app/blog.html", "Blog da A3",
     "Os posts da A3 publicados no próprio site, cada um com URL própria."),
    ("app/blog-blogger.html", "app/blog-blogger.html", "Posts antigos no Blogger · A3",
     "A lista dos posts que continuam no Blogger, com o link de cada um."),
    ("app/espera.html", "app/espera.html", "O que espera você · A3",
     "Só o que depende de decisão ou de um ato seu, com a hora em que foi detectado e o link para fazer."),
    ("app/fechamento.html", "app/fechamento.html", "Fechamento do dia · A3",
     "Os números do dia medidos no próprio repositório, com a série dos últimos sete dias."),
    ("app/falhas.html", "app/falhas.html", "Falhas da manutenção · A3",
     "Histórico do que caiu, quando caiu e quando voltou na verificação de URLs da A3."),
]

INICIO = "<!-- a3-meta -->"
FAIXA_INICIO = "<!-- a3-entrada -->"
FAIXA_FIM = "<!-- /a3-entrada -->"
FIM = "<!-- /a3-meta -->"


# celulas ramo x cidade: entram sozinhas no sitemap e nos metadados
for _arq in sorted(glob.glob("app/blog/*.html")):
    _rel = _arq.replace("\\", "/")
    _nome = os.path.basename(_rel).replace(".html", "").replace("-", " ")
    PAGINAS.append((_rel, _rel, "A3 · " + _nome,
                    "Post do blog da A3 publicado no próprio site."))

for _arq in sorted(glob.glob("app/cidades/*.html")):
    _rel = _arq.replace("\\", "/")
    _nome = os.path.basename(_rel).replace(".html", "").replace("-", " ")
    PAGINAS.append((_rel, _rel, "A3 · " + _nome,
                    "Guia de perguntas para contratar por ramo, escrito para a cidade, sem numero inventado sobre ela."))


def imagem_padrao():
    try:
        dados = json.load(open(REGISTRO, encoding="utf-8"))
        for v in dados.get("videos", []):
            if v.get("poster"):
                return v["poster"]
    except Exception:
        pass
    return BASE + "app/video/promo-padaria-pao-de-ouro.jpg"


def esc(t):
    return (str(t or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;"))


def lastmod(caminho):
    try:
        r = subprocess.run(["git", "log", "-1", "--format=%cI", "--", caminho],
                           capture_output=True, text=True, timeout=20)
        data = (r.stdout or "").strip()
        if data:
            return data
    except Exception:
        pass
    ts = os.path.getmtime(caminho)
    return datetime.fromtimestamp(ts, timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def bloco(titulo, descricao, url, imagem):
    linhas = [INICIO]
    if 'name="description"' not in "":
        pass
    linhas.append('<link rel="canonical" href="%s">' % esc(url))
    linhas.append('<meta property="og:type" content="website">')
    linhas.append('<meta property="og:site_name" content="A3">')
    linhas.append('<meta property="og:title" content="%s">' % esc(titulo))
    linhas.append('<meta property="og:description" content="%s">' % esc(descricao))
    linhas.append('<meta property="og:url" content="%s">' % esc(url))
    linhas.append('<meta property="og:image" content="%s">' % esc(imagem))
    linhas.append('<meta name="twitter:card" content="summary_large_image">')
    linhas.append('<meta name="twitter:title" content="%s">' % esc(titulo))
    linhas.append('<meta name="twitter:description" content="%s">' % esc(descricao))
    linhas.append('<meta name="twitter:image" content="%s">' % esc(imagem))
    linhas.append(FIM)
    return "\n".join(linhas)


def injetar(caminho, titulo, descricao, url, imagem):
    html = open(caminho, encoding="utf-8").read()
    novo = bloco(titulo, descricao, url, imagem)
    if INICIO in html and FIM in html:
        html = re.sub(re.escape(INICIO) + r".*?" + re.escape(FIM), novo, html, flags=re.S)
    else:
        extra = ""
        if 'name="description"' not in html:
            extra = '\n<meta name="description" content="%s">' % esc(descricao)
        if "</head>" in html:
            html = html.replace("</head>", extra + "\n" + novo + "\n</head>", 1)
        else:
            html = novo + "\n" + html
    # uma pagina, um canonical: fica o do bloco, some o que veio antes
    achados = re.findall(r'<link rel="canonical"[^>]*>', html)
    if len(achados) > 1:
        for tag in achados[:-1]:
            html = html.replace(tag, "", 1)
        html = re.sub(r"\n{3,}", "\n\n", html)
    open(caminho, "w", encoding="utf-8").write(html)
    return True


def faixa_entrada():
    """Poe na raiz do site uma faixa que leva ao aplicativo, se ainda nao houver."""
    caminho = "index.html"
    if not os.path.exists(caminho):
        return
    html = open(caminho, encoding="utf-8").read()
    if FAIXA_INICIO in html:
        return
    faixa = (FAIXA_INICIO + '\n<nav style="max-width:960px;margin:0 auto;padding:16px 20px 0;display:flex;'
             'gap:14px;flex-wrap:wrap;font-size:14px">'
             '<a href="app/" style="color:#141414">aplicativo</a>'
             '<a href="app/galeria.html" style="color:#141414">galeria de peças</a>'
             '<a href="app/segmentos/" style="color:#141414">peças por ramo</a>'
             '<a href="app/pedido.html" style="color:#141414">pedir uma peça</a>'
             '<a href="app/painel.html" style="color:#141414">painel</a>'
             '</nav>\n' + FAIXA_FIM + '\n')
    if "<body>" in html:
        html = html.replace("<body>", "<body>\n" + faixa, 1)
    else:
        html = faixa + html
    open(caminho, "w", encoding="utf-8").write(html)
    print("faixa de entrada posta na raiz")


def main():
    faixa_entrada()
    imagem = imagem_padrao()
    feitos = []
    for caminho, rel, titulo, descricao in PAGINAS:
        if not os.path.exists(caminho):
            print("falta:", caminho)
            continue
        injetar(caminho, titulo, descricao, BASE + rel, imagem)
        feitos.append(caminho)

    urls = []
    vistos = set()
    for caminho, rel, titulo, descricao in PAGINAS:
        if not os.path.exists(caminho) or rel in vistos:
            continue
        vistos.add(rel)
        urls.append((BASE + rel, lastmod(caminho)))
    xml = ['<?xml version="1.0" encoding="UTF-8"?>',
           '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for url, quando in urls:
        xml.append("  <url><loc>%s</loc><lastmod>%s</lastmod></url>" % (esc(url), esc(quando)))
    xml.append("</urlset>")
    open("sitemap.xml", "w", encoding="utf-8").write("\n".join(xml) + "\n")
    open("robots.txt", "w", encoding="utf-8").write(
        "User-agent: *\nAllow: /\nSitemap: %ssitemap.xml\n" % BASE)
    print("metadados em %d paginas; sitemap com %d URLs" % (len(feitos), len(urls)))


if __name__ == "__main__":
    main()

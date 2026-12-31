#!/usr/bin/env python3
"""Blog da A3 dentro do proprio site.

Cada post vira uma pagina em app/blog/<slug>.html, com URL propria, canonical,
og e entrada no sitemap. O indice em app/blog.html le o registro app/blog-posts.json.
O texto entra por migracao do que ja esta no repositorio (expandir/*.md): nada e
reescrito e nada e copiado para dois lugares com canonical diferente.
"""
import datetime as dt
import glob
import urllib.request
import json
import os
import re

BASE = "https://a3ecossistema.github.io/a3-rodadas/"
DIR_POSTS = "app/blog"
REGISTRO = "app/blog-posts.json"
INDICE = "app/blog.html"
CELULAS = "app/cidades/celulas.json"


def agora():
    return dt.datetime.now(dt.timezone.utc)


def esc(texto):
    return str(texto).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def blocos(texto):
    """Separa o markdown em titulo e blocos (pergunta em negrito ou paragrafo)."""
    linhas = [l.rstrip() for l in texto.replace("\r", "").split("\n")]
    titulo = ""
    corpo = []
    atual = []
    for linha in linhas:
        if not linha.strip():
            if atual:
                corpo.append("\n".join(atual))
                atual = []
            continue
        if not titulo and not corpo and not atual:
            titulo = linha.strip()
            continue
        atual.append(linha)
    if atual:
        corpo.append("\n".join(atual))
    return titulo, corpo


def e_pergunta(bloco):
    t = bloco.strip()
    return t.startswith("**") and t.endswith("**") and len(t) > 4


def sem_negrito(bloco):
    return bloco.strip().strip("*").strip()


def le_post(caminho):
    slug = os.path.basename(caminho).replace(".md", "")
    with open(caminho, encoding="utf-8") as f:
        titulo, corpo = blocos(f.read())
    partes = []
    resumo = ""
    for b in corpo:
        linhas_bloco = [l.strip() for l in b.split("\n") if l.strip()]
        if linhas_bloco and e_pergunta(linhas_bloco[0]):
            partes.append("<h2>%s</h2>" % esc(sem_negrito(linhas_bloco[0])))
            resto = " ".join(linhas_bloco[1:])
            if resto:
                partes.append("<p>%s</p>" % esc(resto))
        elif e_pergunta(b):
            partes.append("<h2>%s</h2>" % esc(sem_negrito(b)))
        else:
            texto_bloco = " ".join(b.split())
            partes.append("<p>%s</p>" % esc(texto_bloco))
            if not resumo:
                resumo = texto_bloco
    if len(resumo) > 220:
        resumo = resumo[:217].rsplit(" ", 1)[0] + "..."
    return {"slug": slug, "titulo": titulo or slug, "resumo": resumo,
            "corpo": "\n".join(partes), "fonte": caminho}


def pagina(post, publicado_em):
    url = BASE + "app/blog/" + post["slug"] + ".html"
    cidade = "app/cidades/" + post["slug"] + ".html"
    volta_cidade = ""
    if os.path.exists(cidade):
        volta_cidade = ('<p class=volta><a href="../cidades/%s.html">ver a página desta cidade e deste ramo</a></p>'
                        % post["slug"])
    # link contextual para a pagina do ramo, quando o ramo tem pagina
    ramo = ""
    for pedaco in post["slug"].split("-"):
        candidato = os.path.join("app/segmentos", pedaco + ".html")
        if os.path.exists(candidato):
            ramo = pedaco
            break
    if not ramo:
        for tamanho in range(len(post["slug"].split("-")), 0, -1):
            prefixo = "-".join(post["slug"].split("-")[:tamanho])
            if os.path.exists(os.path.join("app/segmentos", prefixo + ".html")):
                ramo = prefixo
                break
    if ramo:
        volta_cidade += ('<p class=volta><a href="../segmentos/%s.html">ver todas as peças e guias deste ramo</a></p>'
                         % ramo)
    return """<!doctype html><html lang=pt-BR><meta charset=utf-8>
<meta name=viewport content="width=device-width,initial-scale=1">
<title>%(titulo)s · Blog A3</title>
<link rel="canonical" href="%(url)s">
<meta property="og:type" content="article">
<meta property="og:site_name" content="A3">
<meta property="og:title" content="%(titulo)s">
<meta property="og:description" content="%(resumo)s">
<meta property="og:url" content="%(url)s">
<meta name="twitter:card" content="summary">
<style>body{margin:0;background:#faf8f4;color:#16181c;font:17px/1.6 system-ui,sans-serif}
.wrap{max-width:42rem;margin:0 auto;padding:28px 20px 60px}h1{font-size:26px;line-height:1.25;margin:0 0 6px}
.data{color:#5d6470;font-size:13px;margin:0 0 22px}h2{font-size:17px;margin:24px 0 6px}
p{color:#2b3138}a{color:#14532d}.volta{margin-top:28px;font-size:14px}
footer{margin-top:28px;font-size:12px;color:#5d6470}
.peca{border:1px solid #dfd8ca;border-radius:12px;background:#fff;padding:14px 16px;margin:28px 0 0}
.peca p{margin:0 0 8px}.peca b{font-size:15px}
.peca a.botao{display:inline-block;background:#14532d;color:#fff;text-decoration:none;padding:9px 14px;border-radius:9px;font-size:14px;font-weight:600}
.peca a.mais{font-size:14px;margin-left:10px}</style>
<div class=wrap><h1>%(titulo)s</h1>
<p class=data>Publicado em %(data)s no site da A3. Este texto também existe no blog antigo, e o canonical aponta para cá.</p>
%(corpo)s
%(volta_cidade)s
<div class=peca>
<p><b>Quer uma peça assim para o seu negócio?</b> Um vídeo de dez segundos com o nome, a cidade e a frase do seu negócio, montado por máquina, sem edição manual. O pedido é um formulário simples.</p>
<p><a class=botao href="../pedido.html">pedir a peça do meu negócio</a><a class=mais href="../como-funciona.html">como funciona</a></p>
</div>
<footer><a href="../blog.html">todos os posts</a> · <a href="../painel.html">painel</a></footer>
</div></html>""" % {"titulo": esc(post["titulo"]), "url": esc(url), "resumo": esc(post["resumo"]),
                    "data": publicado_em, "corpo": post["corpo"], "volta_cidade": volta_cidade}


FEED = "https://a3ecossistema.blogspot.com/feeds/posts/default?alt=json&max-results=150"
LIMPO = re.compile(r"<(script|style)[\s\S]*?</\1>", re.I)


def texto_do_blogger(html_bruto):
    """Mantem paragrafos, subtitulos, listas e links; tira o resto."""
    sem = LIMPO.sub(" ", html_bruto or "")
    sem = re.sub(r"<br\s*/?>", "\n", sem, flags=re.I)
    sem = re.sub(r"</(p|div|h1|h2|h3|li)>", "\n", sem, flags=re.I)
    partes = []
    for bloco in re.split(r"\n+", sem):
        bloco = bloco.strip()
        if not bloco:
            continue
        # subtitulo do blog antigo vira h2: h1..h3, ou um bloco todo em negrito
        if re.match(r"^<h[1-3][^>]*>", bloco, re.I) or re.match(r"^<(b|strong)>[^<]{3,120}</(b|strong)>$", bloco, re.I):
            limpo = re.sub(r"<[^>]+>", "", bloco).strip()
            if limpo:
                partes.append("<h2>%s</h2>" % limpo)
                continue
        bloco = re.sub(r"<(?!a\s|/a)[^>]+>", "", bloco)
        if "<a " in bloco:
            bloco = re.sub(r"<a\s[^>]*href=\"(https?://[^\"]+)\"[^>]*>", r'<a href="\1">', bloco)
        partes.append("<p>%s</p>" % bloco)
    return "\n".join(partes)


def posts_do_blogger():
    """Le o feed publico do blog antigo: titulo, data, link e corpo."""
    try:
        with urllib.request.urlopen(FEED, timeout=45) as r:
            dados = json.loads(r.read().decode("utf-8"))
    except Exception as erro:
        print("blog do site: nao consegui ler o feed do Blogger (%s)" % erro)
        return []
    saida = []
    for e in dados.get("feed", {}).get("entry", []):
        titulo = (e.get("title", {}) or {}).get("$t", "").strip()
        corpo = (e.get("content", {}) or {}).get("$t", "")
        link = ""
        for l in e.get("link", []):
            if l.get("rel") == "alternate":
                link = l.get("href", "")
        if not titulo or not corpo:
            continue
        saida.append({"titulo": titulo, "corpo": texto_do_blogger(corpo),
                      "publicado": (e.get("published", {}) or {}).get("$t", ""),
                      "original": link, "id": (e.get("id", {}) or {}).get("$t", "")})
    return saida


def slug_de(titulo):
    import unicodedata
    s = unicodedata.normalize("NFD", titulo)
    s = "".join(c for c in s if unicodedata.category(c) != "Mn").lower()
    s = re.sub(r"[^a-z0-9]+", "-", s).strip("-")
    return s[:60] or "post"


def main():
    os.makedirs(DIR_POSTS, exist_ok=True)
    celulas = {}
    if os.path.exists(CELULAS):
        with open(CELULAS, encoding="utf-8") as f:
            celulas = json.load(f)
    por_slug = {c.get("post", {}).get("arquivo", "").replace("expandir/", "").replace(".md", ""): c
                for c in celulas.get("celulas", [])}

    anteriores = {}
    if os.path.exists(REGISTRO):
        try:
            with open(REGISTRO, encoding="utf-8") as f:
                for t in json.load(f).get("posts", []):
                    chave = re.sub(r"[^a-z0-9]+", " ", (t.get("titulo") or "").lower()).strip()
                    if chave:
                        anteriores[chave] = t
        except Exception:
            anteriores = {}

    posts = []
    for caminho in sorted(glob.glob("expandir/*.md")):
        post = le_post(caminho)
        celula = por_slug.get(post["slug"])
        publicado_em = (celula or {}).get("gerado_em") or agora().isoformat()
        try:
            data = dt.datetime.fromisoformat(publicado_em.replace("Z", "+00:00"))
            publicado_em = data.astimezone(dt.timezone(dt.timedelta(hours=-3))).strftime("%d/%m/%Y")
        except Exception:
            publicado_em = "data não registrada"
        arquivo = os.path.join(DIR_POSTS, post["slug"] + ".html")
        with open(arquivo, "w", encoding="utf-8") as f:
            f.write(pagina(post, publicado_em))
        url = BASE + "app/blog/" + post["slug"] + ".html"
        posts.append({"slug": post["slug"], "titulo": post["titulo"], "resumo": post["resumo"],
                      "publicado_em": publicado_em, "url": url, "arquivo": arquivo,
                      "fonte": post["fonte"], "canonical": url})
        if celula:
            celula.setdefault("post", {})
            celula["post"]["url"] = url
            celula["post"]["estado"] = "publicado no site"
            celula["post"]["arquivo"] = post["fonte"]

    # migracao do blog antigo: entra o que ainda nao existe como post do site
    ja = {re.sub(r"[^a-z0-9]+", " ", p["titulo"].lower()).strip() for p in posts}
    migrados = 0
    for b in posts_do_blogger():
        chave = re.sub(r"[^a-z0-9]+", " ", b["titulo"].lower()).strip()
        if chave in ja:
            continue
        anterior = anteriores.get(chave) or {}
        slug = anterior.get("slug") or slug_de(b["titulo"])
        if not anterior:
            while os.path.exists(os.path.join(DIR_POSTS, slug + ".html")):
                slug = slug + "-2"
        resumo = re.sub(r"<[^>]+>", "", b["corpo"])
        resumo = " ".join(resumo.split())[:220]
        post = {"slug": slug, "titulo": b["titulo"], "resumo": resumo, "corpo": b["corpo"],
                "fonte": b["original"] or "blogger"}
        try:
            data = dt.datetime.fromisoformat(b["publicado"].replace("Z", "+00:00"))
            quando = data.astimezone(dt.timezone(dt.timedelta(hours=-3))).strftime("%d/%m/%Y")
        except Exception:
            quando = "data não registrada"
        with open(os.path.join(DIR_POSTS, slug + ".html"), "w", encoding="utf-8") as f:
            f.write(pagina(post, quando))
        url = BASE + "app/blog/" + slug + ".html"
        posts.append({"slug": slug, "titulo": b["titulo"], "resumo": resumo,
                      "publicado_em": quando, "url": url,
                      "arquivo": os.path.join(DIR_POSTS, slug + ".html"),
                      "fonte": b["original"] or "blogger", "canonical": url,
                      "origem": "blogger"})
        ja.add(chave)
        migrados += 1

    if celulas:
        with open(CELULAS, "w", encoding="utf-8") as f:
            json.dump(celulas, f, ensure_ascii=False, indent=1)

    with open(REGISTRO, "w", encoding="utf-8") as f:
        json.dump({"gerado_em": agora().isoformat(),
                   "regra": "cada post tem URL propria no site e canonical apontando para ela; o texto entra por migração do que já está no repositório",
                   "total": len(posts), "posts": posts}, f, ensure_ascii=False, indent=1)

    linhas = "".join(
        '<tr><td><a href="blog/%s.html">%s</a></td><td class=hora>%s</td></tr>'
        % (esc(p["slug"]), esc(p["titulo"]), esc(p["publicado_em"])) for p in posts)

    html = """<!doctype html><html lang=pt-BR><meta charset=utf-8>
<meta name=viewport content="width=device-width,initial-scale=1">
<title>Blog da A3</title>
<style>body{margin:0;background:#faf8f4;color:#16181c;font:16px/1.55 system-ui,sans-serif}
.wrap{max-width:56rem;margin:0 auto;padding:28px 20px 60px}h1{font-size:24px;margin:0 0 6px}
p{color:#5d6470;font-size:14px}table{width:100%%;border-collapse:collapse;font-size:15px;background:#fff;margin-top:14px}
td{padding:11px 10px;border-bottom:1px solid #f0ece4}td.hora{white-space:nowrap;color:#5d6470;font-size:13px;text-align:right}
a{color:#14532d;text-decoration:none}footer{margin-top:22px;font-size:12px;color:#5d6470}
.peca{border:1px solid #dfd8ca;border-radius:12px;background:#fff;padding:14px 16px;margin:18px 0 0}
.peca p{margin:0 0 8px}.peca b{font-size:15px}
.peca a.botao{display:inline-block;background:#14532d;color:#fff;text-decoration:none;padding:9px 14px;border-radius:9px;font-size:14px;font-weight:600}
.peca a.mais{font-size:14px;margin-left:10px}</style>
<div class=wrap><h1>Blog da A3</h1>
<p>%d %s publicados no próprio site, cada um com URL própria e canonical apontando para ela. O texto entra por migração do que já está no repositório; nada é reescrito.</p>
<table><tbody>%s</tbody></table>
<div class=peca>
<p><b>Quer uma peça assim para o seu negócio?</b> Um vídeo de dez segundos com o nome, a cidade e a frase do seu negócio, montado por máquina, sem edição manual. O pedido é um formulário simples.</p>
<p><a class=botao href="pedido.html">pedir a peça do meu negócio</a><a class=mais href="como-funciona.html">como funciona</a></p>
</div>
<footer>Registro bruto: <a href="blog-posts.json">blog-posts.json</a>%s · <a href="painel.html">painel</a></footer>
</div></html>""" % (len(posts), "post" if len(posts) == 1 else "posts", linhas,
                                      (' · <a href="blog-blogger.html">posts antigos no Blogger</a>'
                                       if os.path.exists("app/blog-blogger.html") else ""))
    with open(INDICE, "w", encoding="utf-8") as f:
        f.write(html)
    # sitemap e robots do próprio blog: o blog passa a se anunciar sozinho,
    # sem depender do sitemap geral do site
    urls = [BASE + "app/blog.html"] + [BASE + "app/blog/%s.html" % p["slug"] for p in posts]
    linhas_sitemap = "".join(
        "<url><loc>%s</loc></url>" % esc(u) for u in urls)
    sitemap_blog = ('<?xml version="1.0" encoding="UTF-8"?>\n'
                    '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">%s</urlset>\n'
                    % linhas_sitemap)
    with open("app/blog/sitemap.xml", "w", encoding="utf-8") as f:
        f.write(sitemap_blog)
    with open("app/blog/robots.txt", "w", encoding="utf-8") as f:
        f.write("User-agent: *\nAllow: /\nSitemap: %sapp/blog/sitemap.xml\n" % BASE)
    print("blog do site: %d posts (%d migrados do Blogger), índice em %s, sitemap do blog com %d URLs"
          % (len(posts), migrados, INDICE, len(urls)))


if __name__ == "__main__":
    main()

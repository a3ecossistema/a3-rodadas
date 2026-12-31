#!/usr/bin/env python3
"""No Blogger: le o sitemap publico do blog e monta app/blog-blogger.html + app/blog-blogger.json.

Cada post entra com a propria URL, a data do sitemap e o titulo lido do proprio
post (title e og:title). Nada e digitado a mao: se o sitemap nao abrir, a pagina
sai com FALHA e o numero fica n/d, nao zero.
"""
import html
import json
import os
import time
import re
import urllib.error
import urllib.request
from datetime import datetime, timezone, timedelta

BLOG = "https://a3ecossistema.blogspot.com"
SITEMAP = BLOG + "/sitemap.xml"
SAIDA_HTML = "app/blog-blogger.html"
SAIDA_JSON = "app/blog-blogger.json"
FUSO = timezone(timedelta(hours=-3))
LIMITE = 400  # teto de posts lidos por rodada


def pega(url, binario=False):
    pedido = urllib.request.Request(url, headers={"User-Agent": "a3-blog/1.0"})
    with urllib.request.urlopen(pedido, timeout=25) as r:
        dados = r.read()
        return dados if binario else dados.decode("utf-8", "replace")


def posts_do_sitemap(xml):
    itens = re.findall(r"<url>\s*<loc>([^<]+)</loc>\s*(?:<lastmod>([^<]*)</lastmod>)?", xml)
    vistos, lista = set(), []
    for loc, lastmod in itens:
        loc = loc.strip()
        if loc in vistos:
            continue
        vistos.add(loc)
        lista.append({"url": loc, "lastmod": lastmod or None})
    return lista[:LIMITE]


def titulo_do_slug(url):
    """Último recurso: titulo tirado da própria URL, para a lista nunca mostrar a URL crua."""
    pedaco = url.rstrip("/").split("/")[-1]
    if pedaco.endswith(".html"):
        pedaco = pedaco[:-5]
    pedaco = re.sub(r"[-_]+", " ", pedaco).strip()
    return pedaco[:1].upper() + pedaco[1:] if pedaco else None


def titulo_do_post(url):
    """Devolve (titulo, origem). origem "post" quando veio da página; "slug" quando e so palpite."""
    corpo = None
    for tentativa in range(3):
        try:
            corpo = pega(url)
            break
        except Exception:
            time.sleep(1.0 + tentativa)
    if corpo:
        m = re.search(r'<meta property="og:title" content="([^"]+)"', corpo)
        if m:
            t = html.unescape(m.group(1)).strip()
            if t:
                return t, "post"
        m = re.search(r"<title>([^<]+)</title>", corpo)
        if m:
            t = html.unescape(m.group(1)).strip()
            if t:
                return t, "post"
    return titulo_do_slug(url), "slug"


def local(iso):
    if not iso:
        return "—"
    try:
        d = datetime.fromisoformat(iso.replace("Z", "+00:00"))
    except ValueError:
        return iso
    return d.astimezone(FUSO).strftime("%d/%m/%Y %H:%M")



def garante_link_menu():
    """Poe o link da aba instagram no menu de app/index.html, uma vez so.

    Edicao por script: o arquivo tem mais linhas do que o editor web renderiza,
    e reescrever pelo editor trunca. Aqui e cirurgico e idempotente.
    """
    caminho = "app/index.html"
    if not os.path.exists(caminho):
        return False
    html = open(caminho, encoding="utf-8").read()
    if 'href="instagram.html"' in html:
        return False
    alvo = '<a href="painel.html" style="font-size:13px;color:#6b6b6b;text-decoration:none;border-bottom:1px solid #e2ded6">painel</a>'
    if alvo not in html:
        print("menu: ancora do painel não encontrada; nada feito")
        return False
    link = '<a href="instagram.html" style="font-size:13px;color:#6b6b6b;text-decoration:none;border-bottom:1px solid #e2ded6">instagram</a>'
    html = html.replace(alvo, alvo + link, 1)
    open(caminho, "w", encoding="utf-8").write(html)
    print("menu: link da aba instagram posto em app/index.html")
    return True


def main():
    agora = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    erro = None
    try:
        xml = pega(SITEMAP)
        posts = posts_do_sitemap(xml)
    except Exception as e:
        posts, erro = [], "sitemap não abriu: %s" % e

    # titulo: le so os que ainda nao tem titulo guardado (economiza requisicoes)
    anteriores = {}
    try:
        with open(SAIDA_JSON, encoding="utf-8") as f:
            for p in (json.load(f).get("posts") or []):
                if p.get("origem") == "post" and p.get("titulo"):
                    anteriores[p["url"]] = p["titulo"]
    except Exception:
        pass
    for p in posts:
        guardado = anteriores.get(p["url"])
        if guardado:
            p["titulo"], p["origem"] = guardado, "post"
        else:
            p["titulo"], p["origem"] = titulo_do_post(p["url"])

    registro = {
        "gerado_em": agora,
        "fonte": SITEMAP,
        "total": len(posts) if posts else None,
        "erro": erro,
        "posts": posts,
    }
    with open(SAIDA_JSON, "w", encoding="utf-8") as f:
        json.dump(registro, f, ensure_ascii=False, indent=1)

    linhas = []
    for p in posts:
        linhas.append(
            "<li><a href=\"%s\" target=\"_blank\" rel=\"noopener\">%s</a>"
            "<small>%s</small></li>" % (html.escape(p["url"]),
                                        html.escape(p.get("titulo") or p["url"]),
                                        local(p.get("lastmod"))))
    corpo = "\n".join(linhas) if linhas else "<li>FALHA: %s</li>" % html.escape(erro or "sitemap vazio")

    pagina = """<!doctype html><html lang=pt-BR><meta charset=utf-8>
<meta name=viewport content='width=device-width,initial-scale=1'>
<title>A3 · blog, todos os posts</title>
<style>
:root{color-scheme:light}
body{margin:0;background:#faf8f4;color:#16181c;font:16px/1.5 system-ui,-apple-system,Segoe UI,Roboto,sans-serif}
.wrap{max-width:64rem;margin:0 auto;padding:26px 20px 60px}
h1{font-size:24px;margin:0 0 4px}.sub{color:#5d6470;font-size:13px;margin:0 0 18px}
ul{list-style:none;padding:0;margin:0;display:grid;gap:8px}
li{background:#fff;border:1px solid #e3ded4;border-radius:12px;padding:12px 14px}
a{color:#14532d;text-decoration:none;font-weight:600}
small{display:block;color:#6b7280;font-size:12px;margin-top:3px}
.n{color:#5d6470;font-size:13px}
</style>
<div class=wrap>
<h1>A3 · blog</h1>
<p class=sub>%s posts publicados no blog, cada um com a própria URL. Lista gerada em %s a partir do sitemap do blog; nada aqui e digitado a mao.</p>
<ul>
%s
</ul>
<p class=n>Fonte: <a href="%s" target="_blank" rel="noopener">sitemap.xml do blog</a>. Registro bruto: <a href="blog-blogger.json">blog-blogger.json</a>. <a href="painel.html">voltar ao painel</a></p>
</div>
""" % (len(posts) if posts else "n/d", local(agora), corpo, SITEMAP)
    with open(SAIDA_HTML, "w", encoding="utf-8") as f:
        f.write(pagina)

    garante_link_menu()

    print("blog: %s posts no sitemap%s" % (len(posts) if posts else "n/d", (" (" + erro + ")") if erro else ""))
    for p in posts[:3]:
        print("  %s | %s" % (local(p.get("lastmod")), (p.get("titulo") or "")[:60]))


if __name__ == "__main__":
    main()

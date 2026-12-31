#!/usr/bin/env python3
"""Guarda de qualidade do que está publicado.

Roda com o relógio. Para cada página do sitemap confere:
  1) responde 200;
  2) tem <title> não vazio;
  3) tem <link rel=canonical>;
  4) está no sitemap (por construção: a lista sai do próprio sitemap);
  5) os links internos dela respondem;
  6) o texto visível não tem palavra que, em português, só existe com acento.

Quem reprova entra na lista de app/qualidade.html com o motivo, e fica lá até
ser corrigido: a lista é refeita a cada rodada a partir das páginas do sitemap,
não é um histórico que some.

Não corrige nada sozinho: só reprova e mostra onde. Nada de reescrever conteúdo.
"""
import html
import json
import os
import re
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone

BASE = "https://a3ecossistema.github.io/a3-rodadas/"
SITEMAP = BASE + "sitemap.xml"
SAIDA_HTML = "app/qualidade.html"
SAIDA_JSON = "app/qualidade.json"
FUSO = timezone(timedelta(hours=-3))
AGENTE = "a3-qualidade/1.0"
# carimbo da rodada: cada leitura leva um parametro proprio, senao a borda do
# Pages devolve a copia antiga e a guarda reprova pagina que ja foi corrigida
CARIMBO = str(int(datetime.now(timezone.utc).timestamp()))

# palavras que em português só existem com acento (lista conservadora:
# de fora ficam as ambíguas, como "esta", "so", "e", "a")
SEM_ACENTO = [
    "nao", "voce", "preco", "servico", "negocio", "instalacao", "atencao",
    "informacao", "orcamento", "medicao", "tambem", "endereco", "codigo",
    "numero", "publico", "proprio", "propria", "historico", "automatico",
    "automatica", "pagina", "paginas", "conteudo", "relatorio", "usuario",
    "aplicacao", "producao", "duracao", "versao", "configuracao", "opcao",
    "opcoes", "botao", "botoes", "entao", "apos", "area", "unico", "ultimo",
    "proximo", "possivel", "disponivel", "responsavel", "nivel", "uteis",
    "sera", "serao", "duvida", "referencia", "experiencia",
]


def agora():
    return datetime.now(timezone.utc)


def local(dt):
    return dt.astimezone(FUSO).strftime("%d/%m/%Y %H:%M")


def pega(url, timeout=15):
    separador = "&" if "?" in url else "?"
    pedido = urllib.request.Request(url + separador + "guarda=" + CARIMBO,
                                    headers={"User-Agent": AGENTE,
                                             "Cache-Control": "no-cache",
                                             "Pragma": "no-cache"})
    with urllib.request.urlopen(pedido, timeout=timeout) as r:
        return r.getcode(), r.read().decode("utf-8", "replace")


def paginas_do_sitemap():
    try:
        _, xml = pega(SITEMAP, 20)
    except Exception as e:
        return None, "sitemap nao abriu: %s" % type(e).__name__
    urls = re.findall(r"<loc>([^<]+)</loc>", xml)
    return [u.strip() for u in urls if u.strip()], None


def texto_visivel(corpo):
    sem_script = re.sub(r"<(script|style)[\s\S]*?</\1>", " ", corpo, flags=re.I)
    return html.unescape(re.sub(r"<[^>]+>", " ", sem_script))


def prosa(texto):
    """Só prosa entra na varredura de acento.

    Caminho, URL e nome de arquivo não são português: o link para publico.py
    não pode reprovar a página por causa da palavra "publico".
    """
    sem_url = re.sub(r"\S+://\S+", " ", texto)
    return re.sub(r"\S*(?:/|\\.(?:py|mjs|js|json|html|css|xml|txt|md|png|jpg|mp4|webm))\S*",
                  " ", sem_url)


def links_internos(corpo, url_pagina):
    achados = []
    for m in re.finditer(r'href=["\']([^"\'#?]+)', corpo, re.I):
        alvo = m.group(1).strip()
        if "${" in alvo or "%{" in alvo or "{{" in alvo:
            continue
        if alvo.startswith(("mailto:", "tel:", "javascript:")):
            continue
        if alvo.startswith("http"):
            if alvo.startswith(BASE):
                achados.append(alvo.split("#")[0].split("?")[0])
            continue
        if alvo.startswith("/"):
            continue
        base = url_pagina.rsplit("/", 1)[0] + "/"
        achados.append(urllib.parse.urljoin(base, alvo).split("#")[0].split("?")[0])
    return sorted(set(achados))


def arquivo_local(url):
    """O que esta rodada vai publicar. A guarda roda antes do commit, então a
    marca que existe só no arquivo local ainda não está no ar: isso não é
    defeito da página, é publicação em andamento."""
    rel = url.replace(BASE, "") or "index.html"
    for caminho in (rel, rel + "index.html", "app/" + rel):
        try:
            with open(caminho, encoding="utf-8") as f:
                return f.read()
        except Exception:
            continue
    return None


def existe_local(url):
    """O arquivo que a rodada está publicando já existe no checkout?"""
    rel = url.replace(BASE, "")
    if not rel:
        return False
    for caminho in (rel, "app/" + rel):
        if os.path.exists(caminho):
            return True
    return False


def confere(url, cache_links):
    problemas = []
    publicando = []
    local = arquivo_local(url)
    try:
        codigo, corpo = pega(url)
    except urllib.error.HTTPError as e:
        return ["HTTP %s" % e.code], None
    except Exception as e:
        return ["sem resposta (%s)" % type(e).__name__], None
    if codigo != 200:
        problemas.append("HTTP %s" % codigo)
    if not re.search(r"<title>[^<]{3,}</title>", corpo, re.I):
        if local and re.search(r"<title>[^<]{3,}</title>", local, re.I):
            publicando.append("title entra no commit desta rodada")
        else:
            problemas.append("sem <title>")
    if not re.search(r'rel=["\']canonical["\']', corpo, re.I):
        if local and re.search(r'rel=["\']canonical["\']', local, re.I):
            publicando.append("canonical entra no commit desta rodada")
        else:
            problemas.append("sem canonical")
    texto = prosa(texto_visivel(corpo))
    achadas = sorted({p for p in SEM_ACENTO
                      if re.search(r"(?<![\w-])" + p + r"(?![\w-])", texto, re.I)})
    if achadas:
        problemas.append("sem acento: " + ", ".join(achadas[:6]))
    quebrados = []
    for alvo in links_internos(corpo, url):
        if alvo in cache_links:
            ok = cache_links[alvo]
        else:
            try:
                c, _ = pega(alvo, 12)
                ok = (c == 200)
            except Exception:
                ok = False
            cache_links[alvo] = ok
        if not ok:
            if existe_local(alvo):
                # arquivo novo desta rodada: ainda não está no ar, não é link quebrado
                publicando.append("link entra no commit desta rodada: " + alvo.replace(BASE, ""))
            else:
                quebrados.append(alvo.replace(BASE, ""))
    if quebrados:
        problemas.append("link quebrado: " + ", ".join(quebrados[:4]))
    return problemas, publicando


def main():
    quando = agora()
    paginas, erro = paginas_do_sitemap()
    registro = {
        "gerado_em": quando.isoformat().replace("+00:00", "Z"),
        "regra": ("cada pagina do sitemap e conferida: 200, title, canonical, no sitemap, "
                  "links internos e palavra sem acento; quem reprova fica na lista ate corrigir"),
        "conferidas": 0,
        "reprovadas": 0,
        "publicando": 0,
        "orfaas": None,
        "erro": erro,
        "paginas": [],
    }
    if paginas:
        cache = {}
        for url in paginas:
            problemas, publicando = confere(url, cache)
            registro["conferidas"] += 1
            if publicando:
                registro["publicando"] += 1
                registro["paginas_publicando"] = registro.get("paginas_publicando", [])
                registro["paginas_publicando"].append({"url": url, "publicando": publicando})
            if problemas:
                registro["reprovadas"] += 1
                registro["paginas"].append({"url": url, "problemas": problemas})
    else:
        registro["paginas"].append({"url": SITEMAP, "problemas": [erro or "sitemap vazio"]})
        registro["reprovadas"] = 1

    linhas = []
    for p in registro["paginas"]:
        linhas.append("<tr><td><a href='%s'>%s</a></td><td>%s</td></tr>"
                      % (p["url"], p["url"].replace(BASE, "") or "página inicial", "<br>".join(p["problemas"])))
    try:
        with open("app/malha.json", encoding="utf-8") as _f:
            _malha = json.load(_f)
        registro["orfaas"] = _malha.get("orfas_total")
        registro["paginas_na_malha"] = _malha.get("paginas")
    except Exception:
        registro["orfaas"] = None

    corpo_tabela = "\n".join(linhas) or "<tr><td colspan=2>nenhuma página reprovada nesta rodada</td></tr>"
    publicando = registro.get("paginas_publicando", [])
    if publicando:
        itens = "".join("<li><a href='%s'>%s</a>: %s</li>" % (p["url"], p["url"].replace(BASE, ""), "; ".join(p["publicando"]))
                        for p in publicando)
        corpo_publicando = "<h2 style=\"font-size:13px;text-transform:uppercase;letter-spacing:.08em;color:#5d6470;margin:22px 0 8px\">Publicando agora (já está no commit desta rodada)</h2><ul style=\"font-size:14px\">%s</ul>" % itens
    else:
        corpo_publicando = ""
    open(SAIDA_HTML, "w", encoding="utf-8").write("""<!doctype html><html lang=pt-BR><meta charset=utf-8>
<meta name=viewport content="width=device-width,initial-scale=1">
<title>Qualidade do que está no ar · A3</title>
<!-- a3-meta -->
<link rel="canonical" href="https://a3ecossistema.github.io/a3-rodadas/app/qualidade.html">
<meta property="og:type" content="website">
<meta property="og:site_name" content="A3">
<meta property="og:title" content="Qualidade do que está no ar · A3">
<meta property="og:description" content="Cada página do sitemap conferida: title, canonical, link interno e acento. Quem reprova fica na lista até corrigir.">
<meta property="og:url" content="https://a3ecossistema.github.io/a3-rodadas/app/qualidade.html">
<meta property="og:image" content="https://a3ecossistema.github.io/a3-rodadas/app/video/promo-padaria-pao-de-ouro.jpg">
<!-- /a3-meta -->
<style>
:root{color-scheme:light}
body{margin:0;background:#faf8f4;color:#16181c;font:16px/1.55 system-ui,-apple-system,Segoe UI,Roboto,sans-serif}
.wrap{max-width:62rem;margin:0 auto;padding:28px 20px 60px}
h1{font-size:24px;margin:0 0 6px}
p.sub{color:#5d6470;font-size:14px;margin:0 0 16px}
.contas{display:flex;gap:10px;flex-wrap:wrap;margin-bottom:16px}
.conta{background:#fff;border:1px solid #e3ded4;border-radius:12px;padding:10px 14px}
.conta b{display:block;font-size:11px;text-transform:uppercase;letter-spacing:.08em;color:#5d6470}
.conta span{font-size:22px;font-variant-numeric:tabular-nums}
table{width:100%%;border-collapse:collapse;font-size:14px;background:#fff}
th{text-align:left;font-size:11px;text-transform:uppercase;letter-spacing:.07em;color:#5d6470;padding:9px 10px;border-bottom:1px solid #e3ded4}
td{padding:10px;border-bottom:1px solid #f0ece4;vertical-align:top}
td a{color:#14532d;text-decoration:none;word-break:break-all}
footer{margin-top:20px;font-size:12px;color:#5d6470;line-height:1.6}
</style>
<div class=wrap>
<h1>Qualidade do que está no ar</h1>
<p class=sub>%s páginas conferidas em %s. Reprova quem estiver sem title, sem canonical, fora do sitemap, com link interno quebrado ou com palavra sem acento. Página reprovada fica nesta lista até ser corrigida. A coluna "publicando agora" conta a página que já está certa no commit desta rodada mas ainda não no ar: a guarda roda antes da publicação, então não é defeito, é fila.</p>
<div class=contas>
  <div class=conta><b>conferidas</b><span>%d</span></div>
  <div class=conta><b>reprovadas</b><span>%d</span></div>
  <div class=conta><b>órfãs</b><span>%s</span></div>
  <div class=conta><b>publicando agora</b><span>%d</span></div>
</div>
<table><thead><tr><th>Página</th><th>Por quê</th></tr></thead><tbody>
%s
</tbody></table>
%s
<footer>Fonte: <a href="sitemap.xml">sitemap do site</a> e as próprias páginas, conferidas na hora. Registro bruto: <a href="qualidade.json">qualidade.json</a> · <a href="estado.html">oito etapas</a></footer>
</div></html>""" % (registro["conferidas"], local(quando), registro["conferidas"], registro["reprovadas"],
       ("sem dado" if registro.get("orfaas") is None else registro["orfaas"]),
       registro.get("publicando", 0), corpo_tabela, corpo_publicando))

    with open(SAIDA_JSON, "w", encoding="utf-8") as f:
        json.dump(registro, f, ensure_ascii=False, indent=1)
    print("qualidade: %d conferidas, %d reprovadas, %d publicando agora"
          % (registro["conferidas"], registro["reprovadas"], registro.get("publicando", 0)))
    for p in registro["paginas"][:8]:
        print("  reprovada: %s — %s" % (p["url"].replace(BASE, ""), "; ".join(p["problemas"])))


if __name__ == "__main__":
    main()

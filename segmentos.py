#!/usr/bin/env python3
"""Gera uma pagina por segmento em app/segmentos/<slug>.html.

Cada pagina mostra as pecas publicadas daquele ramo, o que a peca faria ali e o
caminho do pedido. Se o ramo ainda nao tem peca, a pagina explica o que a peca
seria em vez de aparecer vazia. Sem preco, sem dado de cliente real, sem rede.
"""
import json
import os
import re
import unicodedata

REGISTRO = "app/video/videos.json"
SAIDA = "app/segmentos"
CIDADE = "Osasco"

SEGMENTOS = [
    {"slug": "padaria", "nome": "Padaria", "segmento": "padaria",
     "palavras": ["padaria", "pao", "confeitaria", "bolo", "salgado"],
     "exemplo": "Tiramos do forno a cada hora.",
     "oque": "Para uma padaria, a peca mostra o nome da casa, a cidade, a frase que o dono fala sobre o forno ou o horario e o contato. O cliente ve em dez segundos o que a padaria faz de melhor."},
    {"slug": "barbearia", "nome": "Barbearia", "segmento": "barbearia",
     "palavras": ["barbearia", "barba", "corte", "sobrancelha"],
     "exemplo": "Atendemos ate as vinte horas.",
     "oque": "Para uma barbearia, a peca mostra o nome, a cidade, a frase do dono sobre horario ou estilo e o contato. Serve para quem passa pelo perfil e quer saber onde cortar hoje."},
    {"slug": "oficina", "nome": "Oficina mecanica", "segmento": "oficina",
     "palavras": ["oficina", "mecanica", "auto center", "pneu", "funilaria", "alinhamento"],
     "exemplo": "Fazemos o orcamento na hora.",
     "oque": "Para uma oficina, a peca mostra o nome, a cidade, a frase do dono sobre o serviço ou o prazo e o contato. Quem esta com o carro parado entende rapido se ali resolve."},
    {"slug": "sacolao", "nome": "Sacolao e mercado", "segmento": "mercado",
     "palavras": ["sacolao", "mercado", "hortifruti", "mercearia", "acougue"],
     "exemplo": "A carga chega de manha cedo.",
     "oque": "Para um sacolao ou mercado, a peca mostra o nome, a cidade, a frase do dono sobre a carga do dia ou a entrega e o contato. O bairro fica sabendo o que chega e quando."},
    {"slug": "papelaria", "nome": "Papelaria", "segmento": "papelaria",
     "palavras": ["papelaria", "impressao", "xerox", "grafica", "encadernacao"],
     "exemplo": "Imprimimos na hora, sem fila.",
     "oque": "Para uma papelaria, a peca mostra o nome, a cidade, a frase do dono sobre prazo ou serviço e o contato. Serve para quem precisa resolver impressao ou copia no mesmo dia."},
    {"slug": "petshop", "nome": "Pet shop", "segmento": "petshop",
     "palavras": ["pet", "banho e tosa", "racao", "veterinaria", "adestramento"],
     "exemplo": "Buscamos seu cachorro em casa.",
     "oque": "Para um pet shop, a peca mostra o nome, a cidade, a frase do dono sobre banho, tosa ou busca em casa e o contato. Quem tem bicho ve o serviço e fala direto."},
]


def sem_acento(texto):
    return "".join(c for c in unicodedata.normalize("NFD", str(texto or "")) if unicodedata.category(c) != "Mn").lower()


def carregar():
    try:
        dados = json.load(open(REGISTRO, encoding="utf-8"))
    except Exception:
        return []
    return [v for v in dados.get("videos", []) if v.get("arquivo")]


def daquele_ramo(v, seg):
    entrada = v.get("entrada") or {}
    if (entrada.get("segmento") or "") == seg["segmento"]:
        return True
    alvo = sem_acento(" ".join([str(entrada.get("nome") or ""), str(entrada.get("serviço") or ""), str(v.get("titulo") or "")]))
    for p in seg["palavras"]:
        if re.search(r"\b" + re.escape(sem_acento(p)) + r"\b", alvo):
            return True
    return False


def esc(t):
    return (str(t or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
            .replace('"', "&quot;").replace("'", "&#39;"))


CSS = """
:root{color-scheme:dark}
*{box-sizing:border-box}
body{margin:0;background:#0b0d10;color:#eceef2;font:16px/1.55 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif}
header{max-width:1000px;margin:0 auto;padding:32px 24px 6px}
.marca{font-size:12px;letter-spacing:3px;color:#98a1b0;text-transform:uppercase}
h1{font-size:28px;margin:8px 0 10px;font-weight:680;letter-spacing:-.3px}
.sub{color:#98a1b0;max-width:640px;margin:0 0 8px}
nav.seg{max-width:1000px;margin:14px auto 0;padding:0 24px;display:flex;gap:8px;flex-wrap:wrap}
nav.seg a{font-size:13px;color:#9fb4d8;text-decoration:none;border:1px solid #1e232b;border-radius:999px;padding:5px 11px}
nav.seg a.on{background:#16202b;color:#eceef2;border-color:#2a3441}
main{max-width:1000px;margin:0 auto;padding:16px 24px 70px}
.grade{display:grid;gap:18px;grid-template-columns:repeat(auto-fill,minmax(220px,1fr));margin:18px 0 0}
.peca{border:1px solid #1e232b;border-radius:14px;overflow:hidden;background:#11151a}
.peca video{width:100%;aspect-ratio:9/16;object-fit:cover;background:#07080a;display:block}
.ficha{padding:10px 12px 14px}
.nome{font-weight:640;font-size:15px}
.cidade{color:#98a1b0;font-size:13px}
.vazio{border:1px solid #1e232b;border-radius:14px;background:#11151a;padding:16px 18px;margin:16px 0 0}
.vazio b{display:block;margin-bottom:6px}
.cta{margin:26px 0 0;padding:18px;border:1px solid #1e232b;border-radius:14px;background:#11151a}
.cta a{display:inline-block;margin-top:10px;font-weight:600;color:#eceef2;background:#1d3b5c;border:1px solid #2c5a8a;padding:11px 16px;border-radius:11px;text-decoration:none}
footer{max-width:1000px;margin:0 auto;padding:0 24px 50px;color:#6b7482;font-size:13px}
"""


def pagina(seg, pecas, todas):
    nav = []
    for s in SEGMENTOS:
        cls = " class=on" if s["slug"] == seg["slug"] else ""
        nav.append('<a href="%s.html"%s>%s</a>' % (s["slug"], cls, esc(s["nome"])))
    corpo = []
    if pecas:
        corpo.append("<h2 style='font-size:15px;text-transform:uppercase;letter-spacing:1.4px;color:#98a1b0;margin:24px 0 0'>Peças deste ramo (%d)</h2>" % len(pecas))
        corpo.append('<div class="grade">')
        for v in pecas:
            e = v.get("entrada") or {}
            poster = v.get("poster")
            corpo.append('<article class="peca">')
            corpo.append('<video controls preload="metadata" playsinline%s src="%s"></video>'
                         % (' poster="%s"' % esc(poster) if poster else "", esc(v.get("arquivo"))))
            quad = (v.get("quadrado") or {}).get("arquivo")
            formato = "vertical 1080×1920"
            if quad:
                formato += ' · <a href="%s" target="_blank" rel="noopener" style="color:#9fb4d8">quadrado 1080×1080</a>' % esc(quad)
            corpo.append('<div class="ficha"><div class="nome">%s</div><div class="cidade">%s</div>'
                         '<div class="cidade">%s</div></div>'
                         % (esc(e.get("nome") or v.get("titulo") or v.get("id")), esc(e.get("cidade") or CIDADE), formato))
            corpo.append("</article>")
        corpo.append("</div>")
    else:
        corpo.append('<div class="vazio"><b>Ainda não há peça deste ramo publicada.</b>'
                     'A peça seria assim: nome do negócio, cidade, a frase falada do dono'
                     ' (por exemplo: “%s”) e o contato no cartão final. Dez segundos, vertical e quadrado,'
                     ' sem edição manual.</div>' % esc(seg["exemplo"]))
    import glob as _glob
    _posts = sorted(_glob.glob("app/blog/%s-*.html" % seg["slug"]))
    _celulas = sorted(_glob.glob("app/cidades/%s-*.html" % seg["slug"]))
    if _posts or _celulas:
        corpo.append('<h2 style="font-size:15px;text-transform:uppercase;letter-spacing:1.4px;color:#98a1b0;margin:26px 0 0">%s: guias e células</h2>' % esc(seg["nome"]))
        corpo.append('<ul style="color:#c9d1de;font-size:14px;line-height:1.7;padding-left:18px">')
        for _p in _posts:
            _nome = os.path.basename(_p).replace(".html", "").replace("-", " ")
            corpo.append('<li><a href="../blog/%s" style="color:#9fb4d8">%s</a></li>' % (esc(os.path.basename(_p)), esc(_nome)))
        for _c in _celulas:
            _nome = os.path.basename(_c).replace(".html", "").replace("-", " ")
            corpo.append('<li><a href="../cidades/%s" style="color:#9fb4d8">célula: %s</a></li>' % (esc(os.path.basename(_c)), esc(_nome)))
        corpo.append("</ul>")
    corpo.append('<div class="cta"><b>Quer a peça do seu negócio?</b><p style="margin:6px 0 0;color:#98a1b0">'
                 'São seis campos: nome, serviço em uma frase, cidade, a frase falada, contato e, se tiver,'
                 ' a foto de fundo e o logo.</p><a href="../pedido.html">Montar o pedido</a></div>')
    return ("<!doctype html><html lang=pt-BR><meta charset=utf-8>"
            "<meta name=viewport content='width=device-width,initial-scale=1'>"
            "<title>Peça de vídeo para %s em %s · A3</title>" % (esc(seg["nome"]), esc(CIDADE)) +
            "<meta name=description content='Peça de vídeo vertical de dez segundos para %s em %s: nome, cidade, frase falada e contato.'>"
            % (esc(seg["nome"]), esc(CIDADE)) +
            "<style>%s</style>" % CSS +
            "<header><div class=marca>A3</div><h1>Peça de vídeo para %s</h1>"
            "<p class=sub>%s</p></header>" % (esc(seg["nome"]), esc(seg["oque"])) +
            "<nav class=seg>%s</nav>" % "".join(nav) +
            "<main>%s</main>" % "".join(corpo) +
            "<footer>Peça gerada automaticamente, sem edição manual. Nomes de exemplo são fictícios. "
            "<a href='../galeria.html' style='color:#9fb4d8'>Ver todas as peças</a> · "
            "<a href='../peca.html' style='color:#9fb4d8'>O que é a peça</a></footer></html>")


def indice(contagem):
    itens = "".join(
        '<li style="margin:8px 0"><a href="%s.html" style="color:#9fb4d8;text-decoration:none">%s</a>'
        ' <span style="color:#6b7482;font-size:13px">%d peça%s</span></li>'
        % (s["slug"], esc(s["nome"]), contagem.get(s["slug"], 0), "" if contagem.get(s["slug"], 0) == 1 else "s")
        for s in SEGMENTOS)
    return ("<!doctype html><html lang=pt-BR><meta charset=utf-8>"
            "<meta name=viewport content='width=device-width,initial-scale=1'>"
            "<title>Peças por ramo · A3</title><style>%s</style>" % CSS +
            "<header><div class=marca>A3</div><h1>Peças por ramo</h1>"
            "<p class=sub>Cada ramo tem sua página, com as peças publicadas e o caminho do pedido.</p></header>"
            "<main><ul style='list-style:none;padding:0'>%s</ul>"
            "<div class=cta><b>Quer a peça do seu negócio?</b><a href='../pedido.html'>Montar o pedido</a></div>"
            "</main><footer><a href='../galeria.html' style='color:#9fb4d8'>Ver todas as peças</a></footer></html>" % itens)


def main():
    os.makedirs(SAIDA, exist_ok=True)
    videos = carregar()
    contagem = {}
    for seg in SEGMENTOS:
        pecas = [v for v in videos if daquele_ramo(v, seg)]
        contagem[seg["slug"]] = len(pecas)
        open(os.path.join(SAIDA, seg["slug"] + ".html"), "w", encoding="utf-8").write(pagina(seg, pecas, videos))
        print("%-11s %d pecas" % (seg["slug"], len(pecas)))
    open(os.path.join(SAIDA, "index.html"), "w", encoding="utf-8").write(indice(contagem))
    print("indice: %d segmentos" % len(SEGMENTOS))


if __name__ == "__main__":
    main()

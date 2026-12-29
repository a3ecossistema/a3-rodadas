#!/usr/bin/env python3
"""Pagina do relatorio diario da producao: app/producao.html.

Le o app/video/videos.json e mostra o que a producao fez: pecas por dia, por
origem, por ramo, quanto tempo de maquina cada render levou (medido no proprio
build) e o que entrou de foto, logo e fundo gerado. Sem rede, sem gasto.
"""
import json
import os
import unicodedata
from datetime import datetime, timezone, timedelta

REGISTRO = "app/video/videos.json"
SAIDA = "app/producao.html"
DIAS = 14

Ramos = {
    "padaria": ["padaria", "pao", "confeitaria", "bolo", "salgado"],
    "barbearia": ["barbearia", "barba", "corte", "sobrancelha"],
    "oficina": ["oficina", "mecanica", "auto center", "pneu", "funilaria", "alinhamento"],
    "sacolao": ["sacolao", "mercado", "hortifruti", "mercearia", "acougue"],
    "papelaria": ["papelaria", "impressao", "xerox", "grafica", "encadernacao"],
    "petshop": ["pet", "banho e tosa", "racao", "veterinaria", "adestramento"],
}


def sem_acento(t):
    return "".join(c for c in unicodedata.normalize("NFD", str(t or "")) if unicodedata.category(c) != "Mn").lower()


def carregar():
    try:
        return json.load(open(REGISTRO, encoding="utf-8")).get("videos", [])
    except Exception:
        return []


def ramo_de(v):
    e = v.get("entrada") or {}
    if e.get("segmento"):
        return e["segmento"]
    alvo = sem_acento(" ".join([str(e.get("nome") or ""), str(e.get("servico") or ""), str(v.get("titulo") or "")]))
    for nome, palavras in Ramos.items():
        for p in palavras:
            if p in alvo:
                return nome
    return "outros"


def dia_de(v):
    g = v.get("gerado_em") or ""
    return g[:10] if len(g) >= 10 else ""


def esc(t):
    return (str(t or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;"))


def main():
    videos = carregar()
    agora = datetime.now(timezone.utc)
    hoje = agora.strftime("%Y-%m-%d")
    limite = (agora - timedelta(days=DIAS - 1)).strftime("%Y-%m-%d")

    por_dia = {}
    for v in videos:
        d = dia_de(v)
        if d:
            por_dia[d] = por_dia.get(d, 0) + 1
    dias = [(limite + timedelta(days=i).__str__() if False else None) for i in range(0)]
    serie = []
    for i in range(DIAS - 1, -1, -1):
        d = (agora - timedelta(days=i)).strftime("%Y-%m-%d")
        serie.append((d, por_dia.get(d, 0)))
    maximo = max([n for _, n in serie] + [1])

    por_origem = {}
    for v in videos:
        o = v.get("origem") or "lote"
        por_origem[o] = por_origem.get(o, 0) + 1

    por_ramo = {}
    for v in videos:
        r = ramo_de(v)
        por_ramo[r] = por_ramo.get(r, 0) + 1

    renders = [v.get("render_segundos") for v in videos if isinstance(v.get("render_segundos"), (int, float))]
    media_render = round(sum(renders) / len(renders), 1) if renders else None
    com_foto = sum(1 for v in videos if (v.get("foto") or {}).get("usada"))
    com_logo = sum(1 for v in videos if (v.get("logo") or {}).get("usada"))
    com_fundo = sum(1 for v in videos if v.get("fundo_gerado"))
    duracoes = [v.get("duracao_medida_s") for v in videos if isinstance(v.get("duracao_medida_s"), (int, float))]
    media_duracao = round(sum(duracoes) / len(duracaoes), 1) if False else (round(sum(duracoes) / len(duracoes), 1) if duracoes else None)

    ultimas = sorted([v for v in videos if v.get("gerado_em")], key=lambda v: v["gerado_em"], reverse=True)[:8]
    hoje_n = por_dia.get(hoje, 0)

    L = []
    L.append("<!doctype html><html lang=pt-BR><meta charset=utf-8>")
    L.append("<meta name=viewport content='width=device-width,initial-scale=1'>")
    L.append("<title>Produção A3</title>")
    L.append("<style>body{font:16px/1.55 system-ui,-apple-system,Segoe UI,Roboto,sans-serif;max-width:64rem;margin:0 auto;"
             "padding:28px 20px 70px;color:#111;background:#fff}"
             "h1{font-size:26px;margin:0 0 6px}h2{font-size:13px;text-transform:uppercase;letter-spacing:.1em;color:#666;margin:28px 0 8px}"
             ".sub{color:#555;margin:0 0 18px}.cartoes{display:grid;gap:12px;grid-template-columns:repeat(auto-fit,minmax(150px,1fr))}"
             ".cartao{border:1px solid #ddd;border-radius:12px;padding:12px 14px}.cartao b{display:block;font-size:22px}"
             ".cartao span{font-size:12px;color:#666}"
             ".barras{display:flex;align-items:flex-end;gap:6px;height:120px;margin:10px 0 4px}"
             ".barra{flex:1;background:#1d3b5c;border-radius:3px 3px 0 0;min-height:2px}"
             ".rot{display:flex;gap:6px;font-size:10px;color:#888}.rot div{flex:1;text-align:center}"
             "table{border-collapse:collapse;width:100%;margin:8px 0}th,td{text-align:left;padding:.35rem .5rem;border-bottom:1px solid #eee;font-size:.92rem}"
             "code{font-size:.85em}</style>")
    L.append("<h1>Produção</h1>")
    L.append("<p class=sub>O que a produção fez, lido do registro de peças. Última leitura: <b>%s</b>.</p>" % agora.strftime("%d/%m/%Y %H:%M UTC"))
    L.append("<div class=cartoes>")
    L.append("<div class=cartao><b>%d</b><span>peças no registro</span></div>" % len(videos))
    L.append("<div class=cartao><b>%d</b><span>peças hoje</span></div>" % hoje_n)
    L.append("<div class=cartao><b>%s</b><span>segundos por render (média medida)</span></div>" % (media_render if media_render is not None else "—"))
    L.append("<div class=cartao><b>%s</b><span>segundos de vídeo (média medida)</span></div>" % (media_duracao if media_duracao is not None else "—"))
    L.append("<div class=cartao><b>%d</b><span>com foto do negócio</span></div>" % com_foto)
    L.append("<div class=cartao><b>%d</b><span>com logo</span></div>" % com_logo)
    L.append("<div class=cartao><b>%d</b><span>com fundo gerado</span></div>" % com_fundo)
    L.append("</div>")

    L.append("<h2>Peças por dia (últimos %d dias)</h2>" % DIAS)
    L.append("<div class=barras>")
    for _, n in serie:
        altura = max(2, round(100 * n / maximo))
        L.append("<div class=barra style='height:%d%%' title='%d'></div>" % (altura, n))
    L.append("</div><div class=rot>")
    for d, _ in serie:
        L.append("<div>%s</div>" % d[8:10])
    L.append("</div>")

    L.append("<h2>Por origem</h2><table><tr><th>Origem</th><th>Peças</th></tr>")
    for o, n in sorted(por_origem.items(), key=lambda x: -x[1]):
        L.append("<tr><td>%s</td><td>%d</td></tr>" % (esc(o), n))
    L.append("</table>")

    L.append("<h2>Por ramo</h2><table><tr><th>Ramo</th><th>Peças</th></tr>")
    for r, n in sorted(por_ramo.items(), key=lambda x: (x[0] == "outros", -x[1])):
        L.append("<tr><td>%s</td><td>%d</td></tr>" % (esc(r), n))
    L.append("</table>")

    L.append("<h2>Últimas peças</h2><table><tr><th>Peça</th><th>Gerada em</th><th>Duração</th><th>Render</th></tr>")
    for v in ultimas:
        L.append("<tr><td><a href='video/%s.mp4'>%s</a></td><td>%s</td><td>%s s</td><td>%s</td></tr>" % (
            esc(v.get("id")), esc(v.get("id")), esc((v.get("gerado_em") or "")[:16].replace("T", " ")),
            v.get("duracao_medida_s") or "—",
            ("%s s" % v.get("render_segundos")) if v.get("render_segundos") is not None else "não medido"))
    L.append("</table>")

    L.append("<p style='color:#666;font-size:13px;margin-top:24px'>Tempo de render é medido dentro do próprio gerador, "
             "do começo do render até o arquivo pronto; peças geradas antes dessa medição aparecem como não medido. "
             "Falhas de produção aparecem na <a href='manutencao.html'>manutenção</a> e na <a href='consistencia.html'>consistência</a>.</p>")
    L.append("<p style='font-size:13px'><a href='./'>app</a> · <a href='galeria.html'>galeria</a> · <a href='painel.html'>painel</a></p>")
    open(SAIDA, "w", encoding="utf-8").write("\n".join(L))
    print("producao: %d pecas, hoje %d, media render %s" % (len(videos), hoje_n, media_render))


if __name__ == "__main__":
    main()

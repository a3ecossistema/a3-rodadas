#!/usr/bin/env python3
"""Os tres tempos: app/tempos.html (+ app/tempos.json).

TEMPO REAL (Tr): de cada pedido que entrou na fila, quanto tempo passou entre a
chegada (issue aberta) e a conclusao comprovada (peca publicada, com URL de
prova). Mediana e p95, em minutos, na janela de 24 h e acumulado.

ATRITO (f): por pedido, (espera + coordenacao) / duracao do ciclo. Espera =
intervalo entre a chegada e o comeco da execucao, mais buracos entre passos.
Coordenacao = passos da execucao que nao produzem peca. A producao e medida no
passo que gera a peca.

TEMPO GASTO e TEMPO ORGANICO: nao existe base de horas registrada, entao saem
como n/d com o selo NAO INSTRUMENTADO. A pagina diz o que falta para medir.

Tudo vem da API publica do GitHub (issues e execucoes) e do registro de pecas.
Nada e estimado: o que nao existe aparece como n/d.
"""
import json
import os
import re
import unicodedata
import urllib.error
import urllib.request
from datetime import datetime, timezone, timedelta

REPO = "a3ecossistema/a3-rodadas"
API = "https://api.github.com"
REGISTRO = "app/video/videos.json"
SAIDA = "app/tempos.html"
HISTORICO = "app/tempos.json"
FUSO = timezone(timedelta(hours=-3))
DONO = "a3ecossistema"
PRODUZ = ("Promo por formulario", "Promo de 12 s", "Lote diario", "Quadrado das pecas")
JANELA_H = 24


def esc(t):
    return (str(t or "").replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;").replace('"', "&quot;"))


def norm(t):
    s = "".join(c for c in unicodedata.normalize("NFD", str(t or "")) if unicodedata.category(c) != "Mn")
    return re.sub(r"[^a-z0-9]+", " ", s.lower()).strip()


def dt(iso):
    if not iso:
        return None
    try:
        d = datetime.fromisoformat(str(iso).replace("Z", "+00:00"))
    except ValueError:
        return None
    if d.tzinfo is None:
        d = d.replace(tzinfo=timezone.utc)
    return d.astimezone(timezone.utc)


def local(iso):
    d = dt(iso)
    return d.astimezone(FUSO).strftime("%d/%m %H:%M") if d else "—"


def min_entre(a, b):
    da, db = dt(a), dt(b)
    if not da or not db:
        return None
    return round((db - da).total_seconds() / 60, 1)


def pct(valor, casas=2):
    return ("%." + str(casas) + "f") % valor


def pega(url):
    pedido = urllib.request.Request(url, headers={
        "Accept": "application/vnd.github+json",
        "User-Agent": "a3-tempos",
    })
    try:
        with urllib.request.urlopen(pedido, timeout=25) as r:
            return json.loads(r.read().decode("utf-8")), None
    except urllib.error.HTTPError as e:
        return None, "HTTP %s" % e.code
    except Exception as e:
        return None, "falha de rede: %s" % e


def ler_pecas():
    try:
        d = json.load(open(REGISTRO, encoding="utf-8"))
        return d.get("videos", [])
    except Exception:
        return []


def mediana(valores):
    v = sorted(valores)
    if not v:
        return None
    m = len(v) // 2
    return v[m] if len(v) % 2 else (v[m - 1] + v[m]) / 2


def p95(valores):
    v = sorted(valores)
    if not v:
        return None
    if len(v) == 1:
        return v[0]
    k = max(0, min(len(v) - 1, int(round(0.95 * (len(v) - 1)))))
    return v[k]


def passos_da_execucao(run_id):
    dados, erro = pega("%s/repos/%s/actions/runs/%s/jobs" % (API, REPO, run_id))
    if not dados:
        return [], erro
    passos = []
    for job in dados.get("jobs") or []:
        for s in job.get("steps") or []:
            passos.append({
                "nome": s.get("name"),
                "inicio": s.get("started_at"),
                "fim": s.get("completed_at"),
                "conclusao": s.get("conclusion"),
            })
    return passos, None


def main():
    agora = datetime.now(timezone.utc)
    tentativa = agora.isoformat().replace("+00:00", "Z")
    problemas = []

    issues, erro_i = pega("%s/repos/%s/issues?state=all&per_page=100" % (API, REPO))
    if issues is None:
        problemas.append("API de issues: %s" % erro_i)
        issues = []
    issues = [i for i in (issues or []) if "pull_request" not in i]

    execucoes, erro_r = pega("%s/repos/%s/actions/workflows/estado.yml/runs?per_page=40&event=issues" % (API, REPO))
    if execucoes is None:
        problemas.append("API de execucoes: %s" % erro_r)
        execucoes = []
    execucoes = (execucoes or {}).get("workflow_runs", []) if isinstance(execucoes, dict) else []

    pecas = ler_pecas()
    pedidos = []
    for i in issues:
        corpo = i.get("body") or ""
        m = re.search(r"Neg[oó]cio:\s*(.+)", corpo)
        nome = (m.group(1).strip() if m else (i.get("title") or "")).replace("Pedido:", "").strip()
        peca = None
        for v in pecas:
            if norm((v.get("entrada") or {}).get("nome")) and norm((v.get("entrada") or {}).get("nome")) == norm(nome):
                peca = v
                break
        item = {
            "numero": i.get("number"),
            "nome": nome,
            "entrada": i.get("created_at"),
            "autor": ((i.get("user") or {}).get("login") or ""),
            "concluido": None,
            "prova": None,
            "ciclo_min": None,
            "espera_min": None,
            "coordenacao_min": None,
            "producao_min": None,
            "f": None,
            "execucao": None,
        }
        if peca:
            item["concluido"] = peca.get("gerado_em")
            item["prova"] = peca.get("arquivo")
            item["ciclo_min"] = min_entre(i.get("created_at"), peca.get("gerado_em"))
            # execucao que atendeu este pedido: primeira execucao de issue criada depois da chegada
            alvo = None
            for r in sorted(execucoes, key=lambda r: r.get("created_at") or ""):
                if (r.get("created_at") or "") >= (i.get("created_at") or ""):
                    alvo = r
                    break
            if alvo:
                item["execucao"] = alvo.get("run_number")
                passos, erro_p = passos_da_execucao(alvo.get("id"))
                if passos:
                    validos = [p for p in passos if p.get("inicio") and p.get("fim")]
                    producao = sum(min_entre(p["inicio"], p["fim"]) or 0 for p in validos
                                   if any(k in (p["nome"] or "") for k in PRODUZ))
                    total_passos = sum(min_entre(p["inicio"], p["fim"]) or 0 for p in validos)
                    coord = round(total_passos - producao, 1)
                    buracos = 0.0
                    for a, b in zip(validos, validos[1:]):
                        d = min_entre(a.get("fim"), b.get("inicio"))
                        if d and d > 0:
                            buracos += d
                    espera = round((min_entre(i.get("created_at"), alvo.get("created_at")) or 0) + buracos, 1)
                    ciclo_run = min_entre(validos[0]["inicio"], validos[-1]["fim"]) or 0
                    total = round(espera + coord + producao, 1)
                    item["espera_min"] = espera
                    item["coordenacao_min"] = coord
                    item["producao_min"] = round(producao, 1)
                    item["f"] = round((espera + coord) / total, 3) if total > 0 else None
                    item["execucao_min"] = ciclo_run
                elif erro_p:
                    problemas.append("passos da execucao %s: %s" % (alvo.get("run_number"), erro_p))
        pedidos.append(item)

    concluidos = [p for p in pedidos if p["ciclo_min"] is not None]
    pendentes = [p for p in pedidos if p["ciclo_min"] is None]
    limite = agora - timedelta(hours=JANELA_H)
    recentes = [p for p in concluidos if dt(p["concluido"]) and dt(p["concluido"]) >= limite]

    def agregado(lista):
        tempos = [p["ciclo_min"] for p in lista if p["ciclo_min"] is not None]
        fs = [p["f"] for p in lista if p["f"] is not None]
        return {
            "n": len(tempos),
            "mediana_min": mediana(tempos),
            "p95_min": p95(tempos),
            "f_medio": round(sum(fs) / len(fs), 3) if fs else None,
            "f_n": len(fs),
        }

    ag_24 = agregado(recentes)
    ag_total = agregado(concluidos)
    faixas = {"f < 0,5": 0, "0,5 a 0,8": 0, "f > 0,8": 0}
    for p in concluidos:
        if p["f"] is None:
            continue
        if p["f"] < 0.5:
            faixas["f < 0,5"] += 1
        elif p["f"] <= 0.8:
            faixas["0,5 a 0,8"] += 1
        else:
            faixas["f > 0,8"] += 1

    # historico versionado
    hist = {"medicoes": []}
    try:
        hist = json.load(open(HISTORICO, encoding="utf-8"))
        if not isinstance(hist.get("medicoes"), list):
            hist["medicoes"] = []
    except Exception:
        pass
    hist["medicoes"].append({
        "medido_em": tentativa,
        "janela_h": JANELA_H,
        "agregado_24h": ag_24,
        "agregado_total": ag_total,
        "pedidos": [{k: p.get(k) for k in ("numero", "nome", "entrada", "concluido", "ciclo_min", "espera_min", "coordenacao_min", "producao_min", "f", "execucao")} for p in pedidos],
        "nao_instrumentado": ["tempo_gasto", "tempo_organico"],
    })
    hist["medicoes"] = hist["medicoes"][-500:]
    json.dump(hist, open(HISTORICO, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    def fmt(v, sufixo=""):
        return "n/d" if v is None else ("%s%s" % (str(round(v, 1)).replace(".", ","), sufixo))

    L = []
    L.append("<!doctype html><html lang=pt-BR><meta charset=utf-8>")
    L.append("<meta name=viewport content='width=device-width,initial-scale=1'>")
    L.append("<title>Os três tempos · A3</title>")
    L.append("<style>"
             ":root{color-scheme:dark}"
             "body{margin:0;background:#0b0d10;color:#e8eaee;font:16px/1.5 system-ui,-apple-system,Segoe UI,Roboto,sans-serif}"
             ".wrap{max-width:72rem;margin:0 auto;padding:26px 20px 60px}"
             "h1{font-size:24px;margin:0 0 4px;letter-spacing:.2px}"
             ".sub{color:#8b94a3;font-size:13px;margin:0 0 20px}"
             ".grade{display:grid;gap:14px;grid-template-columns:repeat(auto-fit,minmax(230px,1fr))}"
             ".cartao{border:1px solid #1d232c;border-radius:14px;padding:14px 16px;background:#10141a}"
             ".cartao .rot{font-size:11px;letter-spacing:.14em;text-transform:uppercase;color:#7d8797}"
             ".cartao .val{font-size:30px;font-weight:650;margin:6px 0 2px;font-variant-numeric:tabular-nums}"
             ".cartao .un{font-size:12px;color:#8b94a3}"
             ".selo{display:inline-block;font-size:10px;letter-spacing:.1em;padding:2px 7px;border-radius:999px;border:1px solid #2b3a2f;color:#7fd39a;margin-top:8px}"
             ".selo.nd{border-color:#4a3a2a;color:#d9a86c}"
             ".selo.modelo{border-color:#2f3f5c;color:#8fb0e0}"
             "h2{font-size:12px;letter-spacing:.14em;text-transform:uppercase;color:#7d8797;margin:26px 0 8px}"
             "table{border-collapse:collapse;width:100%;font-size:13px}"
             "th,td{text-align:left;padding:6px 8px;border-bottom:1px solid #1a2028;font-variant-numeric:tabular-nums}"
             "th{color:#7d8797;font-weight:500}"
             ".n{color:#8b94a3;font-size:12px}"
             "a{color:#8fb0e0;text-decoration:none}"
             ".aviso{border:1px solid #4a3a2a;background:#171310;border-radius:12px;padding:12px 14px;color:#d9c3a6;font-size:13px;margin:12px 0}"
             "</style>")
    L.append("<div class=wrap>")
    L.append("<h1>Os três tempos</h1>")
    L.append("<p class=sub>Medição do ciclo do pedido até a peça publicada. Última medição: <b>%s</b> · fonte: API pública do GitHub (issues e execuções) e o registro de peças.</p>"
             % local(tentativa))

    L.append("<div class=grade>")
    L.append("<div class=cartao><div class=rot>Tempo real · mediana (24 h)</div><div class=val>%s</div><div class=un>minutos, %d pedido(s) concluído(s)</div><span class=selo>%s</span></div>"
             % (fmt(ag_24["mediana_min"]), ag_24["n"], "MEDIDO" if ag_24["n"] else "n/d"))
    L.append("<div class=cartao><div class=rot>Tempo real · p95 (24 h)</div><div class=val>%s</div><div class=un>minutos, p95 da janela</div><span class=selo>%s</span></div>"
             % (fmt(ag_24["p95_min"]), "MEDIDO" if ag_24["n"] else "n/d"))
    L.append("<div class=cartao><div class=rot>Tempo real · acumulado</div><div class=val>%s</div><div class=un>mediana de %d pedido(s); p95 %s</div><span class=selo>%s</span></div>"
             % (fmt(ag_total["mediana_min"]), ag_total["n"], fmt(ag_total["p95_min"]), "MEDIDO" if ag_total["n"] else "n/d"))
    L.append("<div class=cartao><div class=rot>Atrito f · médio</div><div class=val>%s</div><div class=un>espera + coordenação sobre o ciclo; %d pedido(s) com execução medida</div><span class=selo>%s</span></div>"
             % (("n/d" if ag_total["f_medio"] is None else pct(ag_total["f_medio"], 2).replace(".", ",")), ag_total["f_n"], "MEDIDO" if ag_total["f_n"] else "n/d"))
    L.append("<div class=cartao><div class=rot>Tempo gasto</div><div class=val>n/d</div><div class=un>sem base de horas registrada</div><span class=selo nd>NÃO INSTRUMENTADO</span></div>")
    L.append("<div class=cartao><div class=rot>Tempo orgânico</div><div class=val>n/d</div><div class=un>sem base de horas nem de conexões</div><span class=selo nd>NÃO INSTRUMENTADO</span></div>")
    L.append("</div>")

    L.append("<h2>Pedidos medidos (%d)</h2>" % len(pedidos))
    if pedidos:
        L.append("<table><tr><th>Pedido</th><th>Entrou</th><th>Concluído</th><th>Ciclo</th><th>Espera</th><th>Coordenação</th><th>Produção</th><th>f</th><th>Prova</th></tr>")
        for p in sorted(pedidos, key=lambda x: x.get("entrada") or "", reverse=True):
            prova = "<a href='%s'>peça</a>" % esc(p["prova"]) if p.get("prova") else "—"
            L.append("<tr><td>#%s %s</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td></tr>" % (
                esc(p.get("numero")), esc(p.get("nome")), local(p.get("entrada")),
                local(p.get("concluido")) if p.get("concluido") else "—",
                fmt(p.get("ciclo_min"), " min"), fmt(p.get("espera_min"), " min"),
                fmt(p.get("coordenacao_min"), " min"), fmt(p.get("producao_min"), " min"),
                ("n/d" if p.get("f") is None else pct(p.get("f"), 2).replace(".", ",")), prova))
        L.append("</table>")
        L.append("<p class=n>Pedido que não concluiu entra como pendente e fica fora da mediana: %d pendente(s) agora.</p>" % len(pendentes))
    else:
        L.append("<p class=n>Nenhum pedido na fila ainda: não há ciclo para medir.</p>")

    L.append("<h2>Distribuição do atrito</h2>")
    L.append("<table><tr><th>Faixa</th><th>Pedidos</th></tr>")
    for k, v in faixas.items():
        L.append("<tr><td>%s</td><td>%d</td></tr>" % (esc(k), v))
    L.append("</table>")

    # curva do tempo organico: modelo, sem ponto medido
    L.append("<h2>Tempo orgânico por conexões</h2>")
    L.append("<p class=n style='margin:0 0 6px'>Curva de modelo: T(N) = N × (1 − f) × k, com o piso em N_min e o ótimo em N* onde g(N*) = k × [f(N*) + N* × f′(N*)]. "
             "Usa o f medido (%s) só como parâmetro de forma. Nenhum ponto foi medido: não existe registro de conexões nem de horas.</p>"
             % ("n/d" if ag_total["f_medio"] is None else str(ag_total["f_medio"]).replace(".", ",")))
    largura, altura = 640, 200
    f_uso = ag_total["f_medio"] if ag_total["f_medio"] is not None else 0.8
    pontos = []
    for i in range(0, 21):
        n = i / 2.0
        y = n * (1 - f_uso)
        pontos.append((n, y))
    maxy = max(y for _, y in pontos) or 1
    caminho = " ".join(("M" if i == 0 else "L") + "%.1f,%.1f" % (20 + (largura - 40) * n / 10.0, altura - 20 - (altura - 50) * y / maxy)
                      for i, (n, y) in enumerate(pontos))
    L.append("<svg viewBox='0 0 %d %d' width='100%%' height='%d' role='img' aria-label='curva de modelo, sem pontos medidos'>"
             "<rect x='0' y='0' width='%d' height='%d' fill='#0e1218' stroke='#1d232c'/>"
             "<path d='%s' fill='none' stroke='#8fb0e0' stroke-width='2' stroke-dasharray='6 5'/>"
             "<text x='24' y='24' fill='#8fb0e0' font-size='12' font-family='system-ui'>MODELO · nenhum ponto medido</text>"
             "<text x='24' y='%d' fill='#7d8797' font-size='11' font-family='system-ui'>N (conexões) →</text>"
             "</svg>" % (largura, altura, altura, largura, altura, caminho, altura - 6))

    L.append("<h2>O que falta para medir</h2>")
    L.append("<ul class=n style='margin:0;padding-left:18px'>")
    L.append("<li><b>Tempo gasto:</b> precisa de horas de trabalho registradas por ciclo (início e fim de cada sessão humana). Hoje não existe esse registro.</li>")
    L.append("<li><b>Tempo orgânico:</b> precisa do número de conexões ativas e do tempo de vida de cada uma. Hoje não existe registro de conexões.</li>")
    L.append("<li><b>Tempo real:</b> medido só para pedido que chega como issue. Pedido por formulário sem issue não tem hora de chegada registrada.</li>")
    L.append("</ul>")
    if problemas:
        L.append("<div class=aviso><b>Leituras que falharam nesta medição:</b> %s</div>" % esc("; ".join(problemas)))
    L.append("<p class=n style='margin-top:22px'>Histórico versionado em <code>app/tempos.json</code> (%d medições). "
             "Cada ciclo acrescenta uma linha; os números crescem sozinhos.</p>" % len(hist["medicoes"]))
    L.append("<p style='font-size:13px'><a href='fila.html'>fila de pedidos</a> · <a href='producao.html'>produção</a> · <a href='./'>app</a></p>")
    L.append("</div>")
    open(SAIDA, "w", encoding="utf-8").write("\n".join(L))
    print("tempos: %d pedidos, %d concluidos, mediana 24h %s, p95 %s, f medio %s%s" % (
        len(pedidos), len(concluidos), ag_24["mediana_min"], ag_24["p95_min"], ag_total["f_medio"],
        (" | problemas: " + "; ".join(problemas)) if problemas else ""))


if __name__ == "__main__":
    main()

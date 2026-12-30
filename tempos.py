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
import time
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
PASSOS = "app/tempos-passos.json"
FUSO = timezone(timedelta(hours=-3))
DONO = "a3ecossistema"
PRODUZ = ("Promo por formulario", "Promo de 12 s", "Lote diario", "Quadrado das pecas", "Produzir peça", "Produzir peca")
JANELA_H = 24
AMOSTRA_MAX = 40
# marco medido antes dos cortes de cache, com hora e tamanho da amostra
MARCO_ANTES = {
    "medido_em": "2026-12-30T03:54:32Z",
    "minutos_execucao_24h": 41.6,
    "execucoes": 31,
    "pecas_24h": 7,
    "minutos_por_peca": 5.9,
    "nota": "antes dos cortes: ffmpeg e espeak instalados em toda execucao, passos relidos a cada medicao",
}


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
    cabecalhos = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "a3-tempos",
    }
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if token:
        cabecalhos["Authorization"] = "Bearer %s" % token
    pedido = urllib.request.Request(url, headers=cabecalhos)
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
    """Passos e duracao dos jobs de uma execucao. Duracao do job = tempo de maquina, sem fila."""
    time.sleep(0.15)  # ritmo: a API publica limita rajadas de leitura
    dados, erro = pega("%s/repos/%s/actions/runs/%s/jobs" % (API, REPO, run_id))
    if not dados:
        return None, erro
    passos, jobs_min = [], 0.0
    for job in dados.get("jobs") or []:
        d = min_entre(job.get("started_at"), job.get("completed_at"))
        if d is not None and d >= 0:
            jobs_min += d
        for s in job.get("steps") or []:
            passos.append({"nome": s.get("name"), "inicio": s.get("started_at"),
                           "fim": s.get("completed_at"), "conclusao": s.get("conclusion")})
    return {"passos": passos, "jobs_min": round(jobs_min, 2)}, None


def tempo_gasto(execucoes, pecas_publicadas, cache):
    """Tempo gasto de maquina: execucao (job, sem fila), minutos por peca e a quebra por tipo de passo."""
    agora = datetime.now(timezone.utc)
    limite = agora - timedelta(hours=JANELA_H)

    def ini(r):
        return dt(r.get("run_started_at") or r.get("created_at"))

    concluidas = [r for r in execucoes if r.get("status") == "completed"]
    janela = [r for r in concluidas if ini(r) and ini(r) >= limite]
    janela = [r for r in janela if r.get("id")]

    def janela_min(r):
        return min_entre(ini(r), r.get("updated_at"))

    # amostra lida: as mais recentes e as mais longas (a API publica limita leituras por hora)
    recentes = sorted(janela, key=lambda r: ini(r), reverse=True)[:6]
    longas = sorted(janela, key=lambda r: (janela_min(r) or 0), reverse=True)[:AMOSTRA_MAX]
    amostra, vistos = [], set()
    for r in recentes + longas:
        if r["id"] not in vistos:
            vistos.add(r["id"])
            amostra.append(r)
    amostra = amostra[:AMOSTRA_MAX]

    coord = prod = pos = execucao = 0.0
    lidas, sem_passos, do_cache, lidas_agora = 0, 0, 0, 0
    for r in amostra:
        chave = str(r["id"])
        entrada = cache.get(chave)
        if entrada and isinstance(entrada.get("passos"), list) and entrada.get("jobs_min") is not None:
            # execucao concluida nao muda: a duracao lida uma vez vale para sempre
            passos_min = entrada["passos"]
            jobs_min = entrada["jobs_min"]
            do_cache += 1
        else:
            dados, erro = passos_da_execucao(r["id"])
            if not dados or not dados["passos"]:
                sem_passos += 1
                continue
            passos_min = []
            for p in dados["passos"]:
                d = min_entre(p.get("inicio"), p.get("fim"))
                if d is None or d < 0:
                    continue
                passos_min.append([p.get("nome") or "", d])
            jobs_min = dados["jobs_min"]
            cache[chave] = {"jobs_min": jobs_min, "passos": passos_min,
                            "lido_em": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")}
            lidas_agora += 1
        lidas += 1
        execucao += jobs_min
        for nome, d in passos_min:
            if any(k in nome for k in PRODUZ):
                prod += d
            elif nome.startswith("Post "):
                pos += d
            else:
                coord += d

    janela_total = round(sum(janela_min(r) or 0 for r in janela), 1)
    fora = len(janela) - lidas
    execucao = round(execucao, 1)

    pecas_janela = [v for v in pecas_publicadas
                    if dt(v.get("gerado_em")) and dt(v.get("gerado_em")) >= limite]
    por_peca = round(execucao / len(pecas_janela), 1) if pecas_janela and lidas else None
    motivo_por_peca = None
    if not pecas_janela:
        motivo_por_peca = "nenhuma peca publicada nas ultimas %d h" % JANELA_H
    elif not lidas:
        motivo_por_peca = "nenhuma execucao com passos lidos"

    quebra = None
    if lidas:
        quebra = {
            "execucoes_lidas": lidas,
            "execucoes_na_janela": len(janela),
            "amostra": "as mais recentes e as mais longas da janela",
            "coordenacao_min": round(coord, 1),
            "producao_min": round(prod, 1),
            "pos_execucao_min": round(pos, 1),
        }

    return {
        "medido_em": agora.isoformat().replace("+00:00", "Z"),
        "janela_h": JANELA_H,
        "execucoes_24h": len(janela),
        "execucoes_lidas": lidas,
        "execucoes_fora_da_amostra": fora,
        "execucoes_sem_passos": sem_passos,
        "execucoes_do_cache": do_cache,
        "execucoes_lidas_agora": lidas_agora,
        "minutos_execucao_24h": execucao,
        "minutos_janela_24h": janela_total,
        "cobertura": ("%d de %d execuções" % (lidas, len(janela))) if janela else "sem execucoes",
        "execucoes_total_lidas": len(concluidas),
        "minutos_janela_acumulado": round(sum(janela_min(r) or 0 for r in concluidas), 1),
        "pecas_24h": len(pecas_janela),
        "minutos_por_peca": por_peca,
        "motivo_por_peca": motivo_por_peca,
        "quebra": quebra,
        "motivo_quebra": None if quebra else "API nao devolveu os passos das execucoes lidas",
    }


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
    todas, erro_t = pega("%s/repos/%s/actions/workflows/estado.yml/runs?per_page=100" % (API, REPO))
    if todas is None:
        problemas.append("API de execucoes (todas): %s" % erro_t)
        todas = []
    todas = (todas or {}).get("workflow_runs", []) if isinstance(todas, dict) else []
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
                dados_p, erro_p = passos_da_execucao(alvo.get("id"))
                passos = (dados_p or {}).get("passos")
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

    cache_passos = {}
    try:
        cache_passos = json.load(open(PASSOS, encoding="utf-8"))
        if not isinstance(cache_passos, dict):
            cache_passos = {}
    except Exception:
        cache_passos = {}

    hist = {"medicoes": []}
    try:
        hist = json.load(open(HISTORICO, encoding="utf-8"))
        if not isinstance(hist.get("medicoes"), list):
            hist["medicoes"] = []
    except Exception:
        pass

    leitura_ok = not problemas
    if not leitura_ok and hist["medicoes"]:
        # sem leitura da API: nao grava medicao nova, reaproveita a ultima valida
        print("AVISO: leitura da API falhou (%s); mantendo a ultima medicao gravada" % "; ".join(problemas))
        ultima = hist["medicoes"][-1]
        gasto = ultima.get("tempo_gasto") or {"execucoes_lidas": 0}
        ag_24 = ultima.get("agregado_24h", ag_24)
        ag_total = ultima.get("agregado_total", ag_total)
        pedidos = ultima.get("pedidos", pedidos)
        tentativa = ultima.get("medido_em", tentativa)
        concluidos = [p for p in pedidos if p.get("ciclo_min") is not None]
        recentes = concluidos
    else:
        gasto = tempo_gasto(todas, pecas, cache_passos)

    if leitura_ok:
        hist["medicoes"].append({
            "medido_em": tentativa,
            "janela_h": JANELA_H,
            "agregado_24h": ag_24,
            "agregado_total": ag_total,
            "pedidos": [{k: p.get(k) for k in ("numero", "nome", "entrada", "concluido", "ciclo_min", "espera_min", "coordenacao_min", "producao_min", "f", "execucao")} for p in pedidos],
            "tempo_gasto": gasto,
            "custo": {
                "antes": MARCO_ANTES,
                "agora": {
                    "medido_em": tentativa,
                    "minutos_execucao_24h": gasto.get("minutos_execucao_24h"),
                    "execucoes": gasto.get("execucoes_24h"),
                    "pecas_24h": gasto.get("pecas_24h"),
                    "minutos_por_peca": gasto.get("minutos_por_peca"),
                },
                "variacao_pct": (round((gasto["minutos_por_peca"] / MARCO_ANTES["minutos_por_peca"] - 1) * 100, 1)
                                 if gasto.get("minutos_por_peca") else None),
            },
            "nao_instrumentado": ["tempo_organico"],
        })
        hist["medicoes"] = hist["medicoes"][-500:]
        json.dump(hist, open(HISTORICO, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        # cache podado: guarda as 400 execucoes mais recentes lidas
        if len(cache_passos) > 400:
            ordem = sorted(cache_passos.items(), key=lambda kv: kv[1].get("lido_em") or "", reverse=True)[:400]
            cache_passos = dict(ordem)
        json.dump(cache_passos, open(PASSOS, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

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
    g = {
        "execucoes_lidas": gasto.get("execucoes_lidas") or 0,
        "cobertura": gasto.get("cobertura") or "sem leitura",
        "execucoes_24h": gasto.get("execucoes_24h") or 0,
        "execucoes_sem_passos": gasto.get("execucoes_sem_passos") or 0,
        "minutos_execucao_24h": gasto.get("minutos_execucao_24h"),
        "minutos_janela_24h": gasto.get("minutos_janela_24h"),
        "minutos_janela_acumulado": gasto.get("minutos_janela_acumulado"),
        "execucoes_total_lidas": gasto.get("execucoes_total_lidas") or 0,
        "minutos_por_peca": gasto.get("minutos_por_peca"),
        "motivo_por_peca": gasto.get("motivo_por_peca"),
        "pecas_24h": gasto.get("pecas_24h") or 0,
        "quebra": gasto.get("quebra"),
    }
    if g["execucoes_lidas"] and g["minutos_execucao_24h"] is not None:
        q = g["quebra"] or {}
        L.append("<div class=cartao><div class=rot>Tempo gasto · máquina (24 h)</div><div class=val>%s</div>"
                 "<div class=un>minutos de execução (job, sem fila) em %s · %d sem passos lidos · janela das %d execuções: %s min · acumulado %s min nas %d execuções lidas</div>"
                 "<div class=quebra>%s</div><span class=selo>MEDIDO</span></div>"
                 % (str(g["minutos_execucao_24h"]).replace(".", ","), g["cobertura"],
                    g["execucoes_sem_passos"], g["execucoes_24h"],
                    str(g["minutos_janela_24h"]).replace(".", ","),
                    str(g["minutos_janela_acumulado"]).replace(".", ","), g["execucoes_total_lidas"],
                    ("quebra nas %d execuções lidas: coordenação %s min · produção %s min · pós-execução %s min" %
                     (q.get("execucoes_lidas", 0), str(q.get("coordenacao_min", 0)).replace(".", ","),
                      str(q.get("producao_min", 0)).replace(".", ","), str(q.get("pos_execucao_min", 0)).replace(".", ",")))
                    if q else "quebra por passo: não disponível"))
        L.append("<div class=cartao><div class=rot>Minutos por peça · antes e depois</div>"
                 "<div class=val>%s → %s</div><div class=un>antes: %s min por peça em %d execuções (%s) · depois: %s min por peça em %d execuções · variação %s</div>"
                 "<span class=selo%s>%s</span></div>"
                 % (str(MARCO_ANTES["minutos_por_peca"]).replace(".", ","),
                    (str(g["minutos_por_peca"]).replace(".", ",") if g["minutos_por_peca"] is not None else "n/d"),
                    str(MARCO_ANTES["minutos_por_peca"]).replace(".", ","), MARCO_ANTES["execucoes"], local(MARCO_ANTES["medido_em"]),
                    (str(g["minutos_por_peca"]).replace(".", ",") if g["minutos_por_peca"] is not None else "n/d"),
                    g["execucoes_24h"],
                    (("%+.1f%%" % ((g["minutos_por_peca"] / MARCO_ANTES["minutos_por_peca"] - 1) * 100)).replace(".", ",")
                     if g["minutos_por_peca"] is not None else "n/d"),
                    "" if g["minutos_por_peca"] is not None else " nd",
                    "MEDIDO" if g["minutos_por_peca"] is not None else "n/d"))
    else:
        L.append("<div class=cartao><div class=rot>Tempo gasto</div><div class=val>n/d</div><div class=un>nenhuma execução com passos lidos pela API</div><span class=selo nd>NÃO INSTRUMENTADO</span></div>")
    L.append("<div class=cartao><div class=rot>Minutos de máquina por peça</div><div class=val>%s</div><div class=un>%s</div><span class=selo%s>%s</span></div>"
             % (str(g["minutos_por_peca"]).replace(".", ",") if g["minutos_por_peca"] is not None else "n/d",
                ("%s min de execução em 24 h / %d peça(s) na mesma janela" % (str(g["minutos_execucao_24h"]).replace(".", ","), g["pecas_24h"])) if g["minutos_por_peca"] is not None else (g["motivo_por_peca"] or "sem janela medida"),
                "" if g["minutos_por_peca"] is not None else " nd",
                "MEDIDO" if g["minutos_por_peca"] is not None else "n/d"))
    L.append("<div class=cartao><div class=rot>Tempo orgânico</div><div class=val>n/d</div><div class=un>n/d porque não há conexão ativa registrada (nenhum perfil social ou canal conectado que gere alcance orgânico)</div><span class=selo nd>NÃO INSTRUMENTADO</span></div>")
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
    L.append("<li><b>Tempo gasto:</b> agora medido pela duração das execuções do GitHub Actions (máquina). Tempo de trabalho humano por ciclo continua sem registro.</li>")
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
    print("tempo gasto: %s min de execucao em 24h (%s), janela %s min, acumulado %s min; por peca: %s" % (
        gasto.get("minutos_execucao_24h"), gasto.get("cobertura"), gasto.get("minutos_janela_24h"),
        gasto.get("minutos_janela_acumulado"), gasto.get("minutos_por_peca")))
    print("tempos: %d pedidos, %d concluidos, mediana 24h %s, p95 %s, f medio %s%s" % (
        len(pedidos), len(concluidos), ag_24["mediana_min"], ag_24["p95_min"], ag_total["f_medio"],
        (" | problemas: " + "; ".join(problemas)) if problemas else ""))


if __name__ == "__main__":
    main()

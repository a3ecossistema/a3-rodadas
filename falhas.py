#!/usr/bin/env python3
"""Pagina do historico de falhas da manutencao: app/falhas.html.

Le o app/manutencao.json, que a manutencao reescreve a cada rodada, e mostra
o que caiu, quando caiu, quando voltou e quanto tempo ficou fora. Nao faz
verificacao propria, nao toca no manutencao.py e nao inventa nada: se a lista
estiver vazia, a pagina diz isso.

Historico disponivel: a manutencao guarda ate 200 quedas resolvidas e a lista
de falhas abertas da ultima leitura.
"""
import json
from datetime import datetime, timezone, timedelta

ENTRADA = "app/manutencao.json"
SAIDA = "app/falhas.html"
FUSO = timezone(timedelta(hours=-3))


def esc(t):
    return (str(t or "").replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;").replace('"', "&quot;"))


def quando(t):
    """ISO com Z ou offset -> datetime em UTC; None quando nao da para ler."""
    if not t:
        return None
    s = str(t).strip().replace("Z", "+00:00")
    try:
        d = datetime.fromisoformat(s)
    except ValueError:
        return None
    if d.tzinfo is None:
        d = d.replace(tzinfo=timezone.utc)
    return d.astimezone(timezone.utc)


def local(t):
    d = quando(t)
    return d.astimezone(FUSO).strftime("%d/%m %H:%M") if d else "—"


def duracao(segundos):
    if segundos is None:
        return "—"
    s = int(round(segundos))
    if s < 60:
        return "%d s" % s
    m = s // 60
    if m < 60:
        return "%d min" % m
    h, m = divmod(m, 60)
    return "%d h %02d min" % (h, m)


def carregar():
    try:
        return json.load(open(ENTRADA, encoding="utf-8"))
    except Exception:
        return {}


def main():
    d = carregar()
    resolvidas = d.get("resolvidas") or []
    abertas = d.get("falhas_abertas") or []
    verificado_em = d.get("gerado_em")

    quedas = []
    for r in resolvidas:
        caiu, voltou = quando(r.get("caiu_em")), quando(r.get("voltou_em"))
        fora = (voltou - caiu).total_seconds() if (caiu and voltou) else None
        quedas.append({"url": r.get("url"), "tipo": r.get("tipo"), "caiu_em": r.get("caiu_em"),
                       "voltou_em": r.get("voltou_em"), "fora": fora})
    quedas.sort(key=lambda q: q["caiu_em"] or "", reverse=True)

    tempos = sorted(q["fora"] for q in quedas if q["fora"] is not None)
    mediana = None
    if tempos:
        meio = len(tempos) // 2
        mediana = tempos[meio] if len(tempos) % 2 else (tempos[meio - 1] + tempos[meio]) / 2
    maior = tempos[-1] if tempos else None

    por_tipo = {}
    for q in quedas:
        por_tipo[q["tipo"] or "sem tipo"] = por_tipo.get(q["tipo"] or "sem tipo", 0) + 1
    reincidentes = {}
    for q in quedas:
        reincidentes[q["url"]] = reincidentes.get(q["url"], 0) + 1

    L = []
    L.append("<!doctype html><html lang=pt-BR><meta charset=utf-8>")
    L.append("<meta name=viewport content='width=device-width,initial-scale=1'>")
    L.append("<title>Falhas da manutenção · A3</title>")
    L.append("<style>body{font:16px/1.55 system-ui,-apple-system,Segoe UI,Roboto,sans-serif;max-width:64rem;margin:0 auto;"
             "padding:28px 20px 70px;color:#111;background:#fff}"
             "h1{font-size:26px;margin:0 0 6px}h2{font-size:13px;text-transform:uppercase;letter-spacing:.1em;color:#666;margin:28px 0 8px}"
             ".sub{color:#555;margin:0 0 18px}.cartoes{display:grid;gap:12px;grid-template-columns:repeat(auto-fit,minmax(150px,1fr))}"
             ".cartao{border:1px solid #ddd;border-radius:12px;padding:12px 14px}.cartao b{display:block;font-size:22px}"
             ".cartao span{font-size:12px;color:#666}"
             "table{border-collapse:collapse;width:100%;margin:8px 0}th,td{text-align:left;padding:.35rem .5rem;border-bottom:1px solid #eee;font-size:.92rem}"
             "td.u{max-width:30rem;overflow-wrap:anywhere}code{font-size:.85em}"
             ".aberta{background:#fff4f4}</style>")
    L.append("<h1>Falhas da manutenção</h1>")
    L.append("<p class=sub>O que caiu, quando caiu e quando voltou, lido do resultado da última verificação"
             " automática de URLs. Última leitura: <b>%s</b>.</p>"
             % (local(verificado_em) if verificado_em else "não registrada"))

    L.append("<div class=cartoes>")
    L.append("<div class=cartao><b>%d</b><span>falhas abertas agora</span></div>" % len(abertas))
    L.append("<div class=cartao><b>%d</b><span>quedas já resolvidas no histórico</span></div>" % len(quedas))
    L.append("<div class=cartao><b>%s</b><span>tempo mediano fora do ar</span></div>" % duracao(mediana))
    L.append("<div class=cartao><b>%s</b><span>maior tempo fora do ar</span></div>" % duracao(maior))
    L.append("<div class=cartao><b>%d</b><span>URLs verificadas na última leitura</span></div>" % (d.get("total") or 0))
    L.append("</div>")

    L.append("<h2>Falhas abertas agora (%d)</h2>" % len(abertas))
    if abertas:
        L.append("<table><tr><th>URL</th><th>Tipo</th><th>Resposta</th><th>Caiu em</th><th>Fora até a última leitura</th></tr>")
        for f in sorted(abertas, key=lambda x: x.get("caiu_em") or ""):
            caiu = quando(f.get("caiu_em"))
            fim = quando(f.get("verificado_em")) or quando(verificado_em)
            fora = (fim - caiu).total_seconds() if (caiu and fim) else None
            L.append("<tr class=aberta><td class=u><a href='%s'>%s</a></td><td>%s</td><td>%s</td><td>%s</td><td>%s</td></tr>"
                     % (esc(f.get("url")), esc(f.get("url")), esc(f.get("tipo")),
                        esc(f.get("status") or f.get("erro") or "—"), local(f.get("caiu_em")), duracao(fora)))
        L.append("</table>")
    else:
        L.append("<p>Nenhuma falha aberta na última verificação.</p>")

    L.append("<h2>Quedas resolvidas (%d)</h2>" % len(quedas))
    if quedas:
        L.append("<table><tr><th>URL</th><th>Tipo</th><th>Caiu em</th><th>Voltou em</th><th>Ficou fora</th></tr>")
        for q in quedas[:80]:
            L.append("<tr><td class=u><a href='%s'>%s</a></td><td>%s</td><td>%s</td><td>%s</td><td>%s</td></tr>"
                     % (esc(q["url"]), esc(q["url"]), esc(q["tipo"] or "—"),
                        local(q["caiu_em"]), local(q["voltou_em"]), duracao(q["fora"])))
        L.append("</table>")
        if len(quedas) > 80:
            L.append("<p style='font-size:13px;color:#666'>A tabela mostra as 80 quedas mais recentes; o histórico tem %d.</p>" % len(quedas))
    else:
        L.append("<p>Nenhuma queda resolvida registrada até agora. O histórico começa na primeira falha que a"
                 " manutenção registrar e voltar a responder.</p>")

    if por_tipo:
        L.append("<h2>Quedas por tipo de URL</h2><table><tr><th>Tipo</th><th>Quedas</th></tr>")
        for t, n in sorted(por_tipo.items(), key=lambda x: -x[1]):
            L.append("<tr><td>%s</td><td>%d</td></tr>" % (esc(t), n))
        L.append("</table>")

    repetidas = {u: n for u, n in reincidentes.items() if n > 1}
    if repetidas:
        L.append("<h2>URLs que caíram mais de uma vez</h2><table><tr><th>URL</th><th>Quedas</th></tr>")
        for u, n in sorted(repetidas.items(), key=lambda x: -x[1])[:20]:
            L.append("<tr><td class=u><a href='%s'>%s</a></td><td>%d</td></tr>" % (esc(u), esc(u), n))
        L.append("</table>")

    L.append("<p style='color:#666;font-size:13px;margin-top:24px'>Fonte: <code>app/manutencao.json</code>, reescrito pela"
             " verificação automática a cada rodada. A manutenção guarda as 200 quedas resolvidas mais recentes e as falhas"
             " abertas da última leitura; o que passou disso sai do histórico. Horários em Brasília (UTC−3)."
             " Nada aqui é estimado: cada linha é uma leitura registrada.</p>")
    L.append("<p style='font-size:13px'><a href='manutencao.html'>manutenção agora</a> · "
             "<a href='consistencia.html'>consistência</a> · <a href='producao.html'>produção</a> · "
             "<a href='./'>app</a></p>")
    open(SAIDA, "w", encoding="utf-8").write("\n".join(L))
    print("falhas: abertas %d, resolvidas %d, mediana %s" % (len(abertas), len(quedas), duracao(mediana)))


if __name__ == "__main__":
    main()

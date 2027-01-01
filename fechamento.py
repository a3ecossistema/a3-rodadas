#!/usr/bin/env python3
"""Fechamento do dia: os numeros do dia, medidos nos proprios arquivos e no git.

Regra: todo numero sai de um arquivo do repositorio ou do git. O que nao pode ser
medido aparece como "nao medido" com o motivo, nunca como zero. Dia sem rodada
aparece como "sem dado", nao como zero.
"""
import datetime as dt
import json
import os
import re
import subprocess

FUSO = dt.timezone(dt.timedelta(hours=-3))  # America/Sao_Paulo, sem horario de verao
SAIDA_HTML = "app/fechamento.html"
SAIDA_JSON = "app/fechamento.json"
HISTORICO = "app/fechamento-historico.json"
WORKFLOW = ".github/workflows/estado.yml"
JANELA = 7

NAO_MEDIDOS = []


def agora():
    return dt.datetime.now(dt.timezone.utc)


def local(instante):
    return instante.astimezone(FUSO)


def ler_json(caminho, padrao):
    try:
        with open(caminho, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return padrao


def como_data(texto):
    if not texto:
        return None
    try:
        return dt.datetime.fromisoformat(texto.replace("Z", "+00:00"))
    except Exception:
        return None


def dia_de(texto):
    instante = como_data(texto)
    return local(instante).date() if instante else None


def git(*args):
    r = subprocess.run(["git"] + list(args), capture_output=True, text=True)
    return r.stdout if r.returncode == 0 else ""


def pedidos_por_dia():
    dados = ler_json("app/fila.json", {"pedidos": []})
    contagem = {}
    for p in dados.get("pedidos", []):
        d = dia_de(p.get("criado_em"))
        if d:
            contagem[d] = contagem.get(d, 0) + 1
    return contagem


def entregas_por_dia():
    dados = ler_json("app/fila.json", {"pedidos": []})
    contagem = {}
    for p in dados.get("pedidos", []):
        if p.get("estado") != "encerrado" or not (p.get("peca") or {}).get("id"):
            continue
        d = dia_de(p.get("fechado_em"))
        if d:
            contagem[d] = contagem.get(d, 0) + 1
    return contagem


def pecas_por_dia():
    dados = ler_json("app/video/videos.json", {"videos": []})
    contagem = {}
    for v in dados.get("videos", []):
        d = dia_de(v.get("gerado_em"))
        if d:
            contagem[d] = contagem.get(d, 0) + 1
    return contagem


def propostas_por_dia():
    dados = ler_json("app/propostas.json", {"propostas": []})
    contagem = {}
    for p in dados.get("propostas", []):
        d = dia_de(p.get("quando")) or dia_de((p.get("pedido") or {}).get("criado_em"))
        if d:
            contagem[d] = contagem.get(d, 0) + 1
    return contagem


def paginas_por_dia(dia):
    inicio = dt.datetime.combine(dia, dt.time(0, 0), FUSO).isoformat()
    fim = dt.datetime.combine(dia + dt.timedelta(days=1), dt.time(0, 0), FUSO).isoformat()
    saida = git("log", "--since=" + inicio, "--until=" + fim, "--diff-filter=A",
                "--name-only", "--pretty=format:", "--", "*.html")
    return len({linha.strip() for linha in saida.splitlines()
                if linha.strip() and linha.strip().endswith(".html")})


def passos_do_relogio(dia):
    fim = dt.datetime.combine(dia + dt.timedelta(days=1), dt.time(0, 0), FUSO).isoformat()
    sha = git("rev-list", "-1", "--before=" + fim, "HEAD", "--", WORKFLOW).strip()
    if not sha:
        return None
    blob = git("show", sha + ":" + WORKFLOW)
    if not blob:
        return None
    return len(re.findall(r"^      - name:", blob, re.M))


def rodadas_no_dia(dia):
    """Quantos commits do proprio relogio existem nesse dia: prova de que houve rodada."""
    inicio = dt.datetime.combine(dia, dt.time(0, 0), FUSO).isoformat()
    fim = dt.datetime.combine(dia + dt.timedelta(days=1), dt.time(0, 0), FUSO).isoformat()
    saida = git("log", "--since=" + inicio, "--until=" + fim, "--author=a3-estado",
                "--pretty=format:%H", "--", "app/estado.json")
    return len([linha for linha in saida.splitlines() if linha.strip()])


def vendas_por_dia():
    """Valor e estado por dia, lidos das issues de registro (app/vendas.json)."""
    dados = ler_json("app/vendas.json", None)
    if not dados:
        return None
    dias = {}
    vistos = set()
    for r in dados.get("registros", []):
        d = dia_de(r.get("hora")) or dia_de(r.get("criada_em"))
        if not d:
            continue
        linha = dias.setdefault(d, {"com_valor": 0, "enviadas": 0, "aceitas": 0, "recusadas": 0})
        if r.get("valor") is not None:
            chave = (d, r.get("peca"))
            if chave not in vistos:
                vistos.add(chave)
                linha["com_valor"] += 1
        estado = r.get("estado")
        if estado == "enviada":
            linha["enviadas"] += 1
        elif estado == "aceita":
            linha["aceitas"] += 1
        elif estado == "recusada":
            linha["recusadas"] += 1
    return dias


def reprovadas_de_hoje(hoje):
    dados = ler_json("app/qualidade.json", None)
    if not dados or dia_de(dados.get("gerado_em")) != hoje:
        return None
    return dados.get("reprovadas")


def carrega_historico():
    dados = ler_json(HISTORICO, {})
    if not isinstance(dados, dict):
        dados = {}
    dias = dados.get("dias")
    if not isinstance(dias, dict):
        dias = {}
    return {"regra": "um registro por dia, escrito pela ultima rodada do dia; dia sem rodada nao entra",
            "dias": dias}


def guarda_historico(historico, dia, valores):
    historico["dias"][dia.isoformat()] = valores
    chaves = sorted(historico["dias"])[-60:]
    historico["dias"] = {k: historico["dias"][k] for k in chaves}
    with open(HISTORICO, "w", encoding="utf-8") as f:
        json.dump(historico, f, ensure_ascii=False, indent=1)


def numero_ou_nada(valor):
    return valor if isinstance(valor, int) else None


def monta_dia(dia, historico, guardado):
    pedidos = pedidos_por_dia()
    pecas = pecas_por_dia()
    propostas = propostas_por_dia()
    entregas = entregas_por_dia()
    passos = passos_do_relogio(dia)
    passos_antes = passos_do_relogio(dia - dt.timedelta(days=1))
    capacidade = (passos - passos_antes) if (passos is not None and passos_antes is not None) else None
    vendas = vendas_por_dia()
    vendas_dia = (vendas or {}).get(dia)
    reprovadas = guardado.get("reprovadas") if guardado else reprovadas_de_hoje(dia)
    if reprovadas is None and guardado:
        reprovadas = guardado.get("reprovadas")
    return {
        "dia": dia.isoformat(),
        "rodou": rodadas_no_dia(dia) > 0,
        "pedidos_recebidos": pedidos.get(dia, 0),
        "pecas_produzidas": pecas.get(dia, 0),
        "propostas_geradas": propostas.get(dia, 0),
        "entregas": entregas.get(dia, 0),
        "paginas_publicadas": paginas_por_dia(dia),
        "propostas_com_valor": (vendas_dia["com_valor"] if vendas_dia else (0 if vendas is not None else None)),
        "propostas_enviadas": (vendas_dia["enviadas"] if vendas_dia else (0 if vendas is not None else None)),
        "propostas_aceitas": (vendas_dia["aceitas"] if vendas_dia else (0 if vendas is not None else None)),
        "propostas_recusadas": (vendas_dia["recusadas"] if vendas_dia else (0 if vendas is not None else None)),
        "paginas_orfas": numero_ou_nada(ler_json("app/malha.json", {}).get("orfas_total")),
        "reprovadas_na_guarda": numero_ou_nada(reprovadas),
        "capacidade_nova": numero_ou_nada(capacidade),
        "passos_do_relogio": numero_ou_nada(passos),
    }


def motivo_do_zero(chave, valor):
    if valor != 0:
        return ""
    return {
        "pedidos_recebidos": "nenhum pedido novo chegou neste dia",
        "pecas_produzidas": "nenhuma peça nova: o gerador só produz quando há pedido novo",
        "entregas": "nenhum pedido foi marcado como entregue neste dia (issue fechada com peça)",
        "propostas_geradas": "nenhuma proposta nova: a corrente só monta proposta para pedido com issue",
        "paginas_publicadas": "nenhuma página nova entrou no repositório neste dia",
        "capacidade_nova": "nenhum passo novo passou a rodar sozinho neste dia",
        "propostas_com_valor": "nenhuma issue de registro chegou com valor neste dia",
        "propostas_enviadas": "nenhuma issue de registro marcou proposta como enviada neste dia",
        "propostas_aceitas": "nenhuma issue de registro marcou proposta como aceita neste dia",
        "propostas_recusadas": "nenhuma issue de registro marcou proposta como recusada neste dia",
    }.get(chave, "")


def esc(texto):
    return (str(texto).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))


def cartao(rotulo, valor, motivo):
    mostrado = "sem dado" if valor is None else str(valor)
    nota = ("<p class=nota>%s</p>" % esc(motivo)) if motivo else ""
    return "<div class=cartao><div class=rotulo>%s</div><div class=valor>%s</div>%s</div>" % (
        esc(rotulo), esc(mostrado), nota)


def celula(valor):
    return "sem dado" if valor is None else str(valor)


def main():
    hoje = local(agora()).date()
    historico = carrega_historico()
    dia = monta_dia(hoje, historico, historico["dias"].get(hoje.isoformat()))
    guarda_historico(historico, hoje, {
        "pedidos_recebidos": dia["pedidos_recebidos"],
        "pecas_produzidas": dia["pecas_produzidas"],
        "propostas_geradas": dia["propostas_geradas"],
        "entregas": dia["entregas"],
        "paginas_publicadas": dia["paginas_publicadas"],
        "reprovadas": dia["reprovadas_na_guarda"],
        "passos_do_relogio": dia["passos_do_relogio"],
    })

    serie = []
    for volta in range(JANELA - 1, -1, -1):
        d = hoje - dt.timedelta(days=volta)
        registro = historico["dias"].get(d.isoformat())
        item = monta_dia(d, historico, registro)
        if not item["rodou"]:
            serie.append({"dia": d.isoformat(), "sem_dado": True})
            continue
        serie.append(item)

    gerado = local(agora())
    saida = {
        "gerado_em": gerado.isoformat(),
        "dia": dia["dia"],
        "regra": "cada número sai de um arquivo do repositório ou do git; o que não pode ser medido aparece como não medido com o motivo; dia sem rodada aparece como sem dado",
        "numeros": dia,
        "serie": serie,
        "nao_medidos": [{"numero": n, "motivo": m} for n, m in NAO_MEDIDOS],
    }
    with open(SAIDA_JSON, "w", encoding="utf-8") as f:
        json.dump(saida, f, ensure_ascii=False, indent=1)

    linhas = []
    linhas_venda = []
    for item in serie:
        if item.get("sem_dado"):
            linhas.append("<tr><td>%s</td><td colspan=7 class=fraco>sem dado: nenhuma rodada registrada neste dia</td></tr>"
                          % esc(item["dia"][8:10] + "/" + item["dia"][5:7]))
            linhas_venda.append("<tr><td>%s</td><td colspan=4 class=fraco>sem dado: nenhuma rodada registrada neste dia</td></tr>"
                                % esc(item["dia"][8:10] + "/" + item["dia"][5:7]))
        else:
            linhas.append("<tr><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td></tr>" % (
                esc(item["dia"][8:10] + "/" + item["dia"][5:7]),
                celula(item["pedidos_recebidos"]), celula(item["pecas_produzidas"]),
                celula(item.get("entregas")), celula(item["propostas_geradas"]),
                celula(item["paginas_publicadas"]),
                celula(item["reprovadas_na_guarda"]), celula(item["capacidade_nova"])))
            linhas_venda.append("<tr><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td></tr>" % (
                esc(item["dia"][8:10] + "/" + item["dia"][5:7]),
                celula(item["propostas_com_valor"]), celula(item["propostas_enviadas"]),
                celula(item["propostas_aceitas"]), celula(item["propostas_recusadas"])))

    if any(dia[k] is None for k in ("propostas_com_valor", "propostas_enviadas",
                                    "propostas_aceitas", "propostas_recusadas")):
        faltando = ("<p>O registro de vendas ainda não foi lido nesta rodada, então os quatro números de venda "
                    "aparecem como sem dado. A rodada seguinte preenche.</p>")
    else:
        faltando = ""
    nao_medido = faltando
    if NAO_MEDIDOS:
        nao_medido = ("<h2>O que não dá para medir hoje</h2><ul>%s</ul>"
                      % "".join("<li><b>%s</b>: não medido, porque %s.</li>" % (esc(n), esc(m))
                                for n, m in NAO_MEDIDOS))
    cartoes = "".join([
        cartao("Pedidos recebidos", dia["pedidos_recebidos"], motivo_do_zero("pedidos_recebidos", dia["pedidos_recebidos"])),
        cartao("Peças produzidas", dia["pecas_produzidas"], motivo_do_zero("pecas_produzidas", dia["pecas_produzidas"])),
        cartao("Entregues", dia["entregas"], motivo_do_zero("entregas", dia["entregas"])),
        cartao("Propostas geradas", dia["propostas_geradas"], motivo_do_zero("propostas_geradas", dia["propostas_geradas"])),
        cartao("Com valor preenchido", dia["propostas_com_valor"], motivo_do_zero("propostas_com_valor", dia["propostas_com_valor"])),
        cartao("Enviadas", dia["propostas_enviadas"], motivo_do_zero("propostas_enviadas", dia["propostas_enviadas"])),
        cartao("Aceitas", dia["propostas_aceitas"], motivo_do_zero("propostas_aceitas", dia["propostas_aceitas"])),
        cartao("Recusadas", dia["propostas_recusadas"], motivo_do_zero("propostas_recusadas", dia["propostas_recusadas"])),
        cartao("Páginas publicadas", dia["paginas_publicadas"], motivo_do_zero("paginas_publicadas", dia["paginas_publicadas"])),
        cartao("Reprovadas na guarda", dia["reprovadas_na_guarda"], ""),
        cartao("Páginas órfãs", dia["paginas_orfas"], ""),
        cartao("Capacidade nova no dia", dia["capacidade_nova"], motivo_do_zero("capacidade_nova", dia["capacidade_nova"])),
    ])

    html = """<!doctype html><html lang=pt-BR><meta charset=utf-8>
<meta name=viewport content="width=device-width,initial-scale=1">
<title>Fechamento do dia · A3</title>
<style>body{margin:0;background:#faf8f4;color:#16181c;font:16px/1.55 system-ui,sans-serif}
.wrap{max-width:60rem;margin:0 auto;padding:28px 20px 60px}h1{font-size:24px;margin:0 0 6px}
h2{font-size:15px;margin:30px 0 10px;text-transform:uppercase;letter-spacing:.07em;color:#5d6470}
p{color:#5d6470;font-size:14px}.cartoes{display:flex;flex-wrap:wrap;gap:10px;margin:16px 0 4px}
.cartao{background:#fff;border:1px solid #e3ded4;border-radius:8px;padding:12px 16px;min-width:150px}
.rotulo{font-size:11px;text-transform:uppercase;letter-spacing:.07em;color:#5d6470}
.valor{font-size:26px;font-weight:600;margin-top:2px}.nota{font-size:12px;margin:4px 0 0;max-width:190px}
table{width:100%%;border-collapse:collapse;font-size:14px;background:#fff}
th{text-align:left;font-size:11px;text-transform:uppercase;letter-spacing:.07em;color:#5d6470;padding:9px 10px;border-bottom:1px solid #e3ded4}
td{padding:9px 10px;border-bottom:1px solid #f0ece4}.fraco{color:#8a9099}
ul{font-size:14px;color:#5d6470;padding-left:20px}footer{margin-top:24px;font-size:12px;color:#5d6470}
a{color:#14532d;text-decoration:none}</style>
<div class=wrap><h1>Fechamento do dia</h1>
<p>Dia %s, no horário de São Paulo. Gerado em %s pelo relógio do GitHub Actions. Cada número sai de um arquivo do repositório ou do git; número que não pode ser medido aparece como não medido, com o motivo.</p>
<div class=cartoes>%s</div>
<h2>Últimos sete dias</h2>
<table><thead><tr><th>Dia</th><th>Pedidos</th><th>Peças</th><th>Entregues</th><th>Propostas</th><th>Páginas</th><th>Reprovadas</th><th>Capacidade nova</th></tr></thead>
<tbody>%s</tbody></table>
<h2>Vendas registradas por issue</h2>
<table><thead><tr><th>Dia</th><th>Com valor</th><th>Enviadas</th><th>Aceitas</th><th>Recusadas</th></tr></thead>
<tbody>%s</tbody></table>
<p>O valor é o que foi digitado na proposta; o sistema não sugere número. Só entra aqui a proposta cuja issue de registro foi enviada.</p>
%s
<footer>Fonte: app/fila.json, app/propostas.json, app/video/videos.json, app/qualidade.json e o histórico do git. Registro bruto: <a href="fechamento.json">fechamento.json</a> · <a href="qualidade.html">guarda de qualidade</a> · <a href="estado.html">oito etapas</a></footer>
</div></html>""" % (
        esc(dia["dia"][8:10] + "/" + dia["dia"][5:7] + "/" + dia["dia"][0:4]),
        esc(gerado.strftime("%d/%m/%Y %H:%M")),
        cartoes, "".join(linhas), "".join(linhas_venda), nao_medido)

    with open(SAIDA_HTML, "w", encoding="utf-8") as f:
        f.write(html)
    print("fechamento: %s, pedidos %d, peças %d, propostas %d, páginas %d, reprovadas %s" % (
        dia["dia"], dia["pedidos_recebidos"], dia["pecas_produzidas"],
        dia["propostas_geradas"], dia["paginas_publicadas"], dia["reprovadas_na_guarda"]))


if __name__ == "__main__":
    main()

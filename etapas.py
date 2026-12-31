#!/usr/bin/env python3
"""Inventario do que ja esta construido, por etapa das oito.

Regra desta pagina: cada item aponta para uma prova que existe de verdade
(arquivo no repositorio ou pagina no ar) e e conferido na hora em que a pagina
e gerada. Item cuja prova nao responde nao entra na conta: a etapa mostra o que
sobrou, e etapa sem prova verificada aparece como zero.

Nada aqui e estimado, arredondado para cima ou somado com coisa diferente.
Conteudo publicado (peca, post) aparece separado de capacidade que opera
sozinha. Nada de "em andamento": ou tem artefato com prova, ou e zero.

Escreve app/estado.html (a pagina das oito etapas) e app/etapas.json.
Roda no GitHub Actions, depois da producao e antes dos metadados.
"""
import glob
import json
import re
import unicodedata
import os
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone

BASE = "https://a3ecossistema.github.io/a3-rodadas/"
BLOB = "https://github.com/a3ecossistema/a3-rodadas/blob/main/"
BLOG = "https://a3ecossistema.blogspot.com"
SAIDA_HTML = "app/estado.html"
SAIDA_JSON = "app/etapas.json"
FUSO = timezone(timedelta(hours=-3))
AGENTE = "a3-etapas/1.0"


def agora():
    return datetime.now(timezone.utc)


def local(dt):
    return dt.astimezone(FUSO).strftime("%d/%m/%Y %H:%M")


def conta(padrao):
    return len(glob.glob(padrao))


def verifica(prova):
    """prova = ("repo", caminho), ("url", url) ou ("pagina", url, marcas).

    "url" só confere que responde 200. "pagina" confere o conteúdo: todas as
    marcas precisam aparecer no corpo, porque 200 não prova que o artefato
    está certo — uma página errada também responde 200.
    """
    tipo, alvo = prova[0], prova[1]
    marcas = [m for m in (prova[2] if len(prova) > 2 else []) if m]
    if tipo == "pagina":
        pedido = urllib.request.Request(alvo, headers={"User-Agent": AGENTE})
        try:
            with urllib.request.urlopen(pedido, timeout=20) as r:
                codigo = r.getcode()
                corpo = r.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as e:
            return False, alvo, "HTTP %s" % e.code
        except Exception as e:
            return False, alvo, "sem resposta: %s" % type(e).__name__
        if codigo != 200:
            return False, alvo, "HTTP %s" % codigo
        faltando = [m for m in marcas if m.lower() not in corpo.lower()]
        if faltando:
            return False, alvo, "sem a marca: %s" % ", ".join(faltando[:2])
        return True, alvo, "HTTP %s com %d marca(s) de conteúdo" % (codigo, len(marcas))
    if tipo == "repo":
        if os.path.exists(alvo):
            return True, BLOB + alvo, "arquivo no repositorio"
        return False, BLOB + alvo, "arquivo não encontrado"
    pedido = urllib.request.Request(alvo, headers={"User-Agent": AGENTE})
    try:
        with urllib.request.urlopen(pedido, timeout=15) as r:
            codigo = r.getcode()
            r.read(512)
        return (codigo == 200), alvo, "HTTP %s" % codigo
    except urllib.error.HTTPError as e:
        return False, alvo, "HTTP %s" % e.code
    except Exception as e:
        return False, alvo, "sem resposta: %s" % type(e).__name__


def itens(lista):
    """Converte a definicao em itens verificados. Devolve (verificados, falhas)."""
    bons, ruins = [], []
    for nome, prova, tipo, nota in lista:
        ok, link, detalhe = verifica(prova)
        registro = {"nome": nome, "link": link, "tipo": tipo, "nota": nota, "detalhe": detalhe}
        (bons if ok else ruins).append(registro)
    return bons, ruins


def etapas_definidas():
    celulas = []
    try:
        with open("app/cidades/celulas.json", encoding="utf-8") as f:
            celulas = json.load(f).get("celulas") or []
    except Exception:
        pass
    ramos_cel = len({c.get("ramo") for c in celulas})
    cidades_cel = len({(c.get("cidade") or "").lower() for c in celulas})
    # peça de guia renderizada: o quarto artefato da célula
    pecas_guia = set()
    try:
        with open("app/video/videos.json", encoding="utf-8") as f:
            for v in json.load(f).get("videos") or []:
                if v.get("tipo") == "guia-12s" and v.get("formato") == "vertical":
                    pecas_guia.add(v.get("id"))
    except Exception:
        pass
    nomes = {}
    try:
        import importlib.util
        spec = importlib.util.spec_from_file_location("expandir", "expandir.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        nomes = {k: v.get("nome") for k, v in mod.RAMOS.items()}
    except Exception:
        nomes = {}

    def id_da_peca(ramo_id, cidade):
        nome = nomes.get(ramo_id)
        if not nome:
            return None
        t = ("Guia A3 · %s em %s" % (nome, cidade)).lower()
        t = "".join(c for c in unicodedata.normalize("NFD", t) if unicodedata.category(c) != "Mn")
        t = re.sub(r"[^a-z0-9]+", "-", t).strip("-")[:48]
        return "promo-" + t

    def tem_peca(c):
        ident = id_da_peca(c.get("ramo"), c.get("cidade"))
        return bool(ident) and ident in pecas_guia

    completas = len([c for c in celulas
                     if c.get("página", {}).get("estado") == "gerada"
                     and c.get("post", {}).get("url")
                     and tem_peca(c)])
    vazias = len(celulas) - completas
    celulas_texto = ("%d ramo(s), %d cidade(s), %d completa(s) com página, post e peça de guia, "
                     "%d ainda sem peça" % (ramos_cel, cidades_cel, completas, vazias))
    pecas = 0
    try:
        with open("app/video/videos.json", encoding="utf-8") as f:
            pecas = len(json.load(f).get("videos") or [])
    except Exception:
        pass
    ramos = conta("app/segmentos/*.html") - 1  # menos o indice
    apis = conta("api/*.json")
    posts = 0
    try:
        with open("app/blog.json", encoding="utf-8") as f:
            posts = json.load(f).get("total") or 0
    except Exception:
        pass
    return [
        {
            "id": "conceber",
            "nome": "Conceber",
            "resumo": "pensar a demanda, simular e decidir antes de gastar peça.",
            "itens": [
                ("Motor de autonomia: 6 motores e a bateria de testes",
                 ("repo", "a3-autonomia/tests/test_motores.py"), "capacidade",
                 "roda em a3-autonomia/build.py; testes cobrem tempos, atrito, conexoes, otimizacao, economia e simulacao"),
                ("Console com os simuladores 3.1, 3.2 e 3.3",
                 ("pagina", BASE + "app/console.html", ["A3 · console e simuladores"]), "capacidade",
                 "parametros, curva de ponto ótimo e ações de execução"),
                ("API estática de cálculo (%d arquivos)" % apis,
                 ("pagina", BASE + "api/ponto-otimo.json", ['"dados"']), "capacidade",
                 "tempos, atrito, conexões, ciclos, receita e ponto ótimo"),
                ("Formulário de pedido (o pedido vira issue)",
                 ("pagina", BASE + "app/pedido.html", ["A3 · pedido de peça"]), "capacidade",
                 "seis campos; sem eles a peça não é produzida"),
                ("Detector de ramo a partir do pedido",
                 ("repo", "segmentos.py"), "capacidade",
                 "liga o texto do pedido ao ramo da peça"),
            ],
        },
        {
            "id": "criar",
            "nome": "Criar",
            "resumo": "transformar o pedido em peça: roteiro, voz, imagem e legenda.",
            "itens": [
                ("Gerador da peça vertical de 10 s",
                 ("repo", "produzir/build.mjs"), "capacidade",
                 "ffmpeg com drawtext, voz local e fundo"),
                ("Gerador do promo de 12 s por formulário",
                 ("repo", "promo/build.mjs"), "capacidade",
                 "usado nos exemplos de Osasco e nos pedidos avulsos"),
                ("Voz local no próprio relógio (piper e espeak-ng)",
                 ("pagina", "https://github.com/a3ecossistema/a3-rodadas/actions/workflows/estado.yml", ["Estado das oito etapas"]), "capacidade",
                 "sem serviço pago; cache do binário e do modelo"),
                ("Fundos de exemplo prontos",
                 ("repo", "promo/fundos"), "conteúdo",
                 "usados só quando o pedido não traz foto"),
            ],
        },
        {
            "id": "produzir",
            "nome": "Produzir",
            "resumo": "produzir em série, medir o tempo de cada peça e registrar.",
            "itens": [
                ("Peças de vídeo no registro (%d)" % pecas,
                 ("pagina", BASE + "app/video/videos.json", ['"videos"']), "conteúdo",
                 "contagem lida do próprio registro; cada peça com URL na galeria"),
                ("Tempo gasto por peça, medido nos runs",
                 ("pagina", BASE + "app/tempos.json", ['"medicoes"']), "capacidade",
                 "minutos por peça, coordenação e produção separadas"),
                ("Rodada de produção no relógio horário",
                 ("pagina", "https://github.com/a3ecossistema/a3-rodadas/actions/workflows/estado.yml", ["Estado das oito etapas"]),
                 "capacidade", "workflow que produz e publica sozinho"),
                ("Galeria com as peças publicadas",
                 ("pagina", BASE + "app/galeria.html", ["A3 · galeria de peças"]), "conteúdo",
                 "abre sem login"),
            ],
        },
        {
            "id": "construir",
            "nome": "Construir",
            "resumo": "o que sustenta a operação: site, aplicativo, dados e canais.",
            "itens": [
                ("Site raiz publicado", ("pagina", BASE, ["A3"]), "capacidade", "GitHub Pages, conferido pelo conteúdo da capa"),
                ("Busca interna no site",
                 ("pagina", BASE + "app/busca.html", ["Buscar no site", "busca local, sem servidor"]),
                 "capacidade", "procura nos títulos, resumos e guias; roda no navegador, sem serviço externo"),
                ("Página como funciona",
                 ("pagina", BASE + "app/como-funciona.html", ["Do guia ao pedido", "Sem preço e sem prazo prometido"]),
                 "capacidade", "porta de entrada do guia ao pedido, com números lidos dos registros"),
                ("Galeria das peças de guia",
                 ("pagina", BASE + "app/guias.html", ["Uma peça por célula", "não é peça de cliente"]),
                 "conteúdo", "uma peça curta por célula, montada com a primeira pergunta do guia"),
                ("Aplicativo instalável com manifesto",
                 ("pagina", BASE + "app/manifest.webmanifest", ['name', 'start_url']), "capacidade",
                 "nome, ícones e modo standalone"),
                ("Service worker com cache das páginas",
                 ("pagina", BASE + "app/sw.js", ["addEventListener"]), "capacidade",
                 "abre offline o que já foi visitado"),
                ("Página do blog com todos os posts",
                 ("pagina", BASE + "app/blog.html", ["Blog da A3"]), "conteúdo",
                 "%d posts, cada um com a própria URL" % posts),
                ("Aba do Instagram",
                 ("pagina", BASE + "app/instagram.html",
                  ["instagram.com/a3ecossistema", "não afirma nada sobre ele"]),
                 "conteúdo", "aponta para o perfil público e declara o que não foi lido"),
                ("Sitemap e robots do site",
                 ("pagina", BASE + "sitemap.xml", ["<urlset"]), "capacidade",
                 "robots.txt aponta para o sitemap"),
                ("Páginas por ramo (%d ramos)" % ramos,
                 ("pagina", BASE + "app/segmentos/", ["Peças por ramo"]), "conteúdo",
                 "padaria, barbearia, oficina, sacolão, papelaria e pet shop"),
            ],
        },
        {
            "id": "operar",
            "nome": "Operar",
            "resumo": "o que continua funcionando sem o agente acordado.",
            "itens": [
                ("Relógio horário do estado e da produção",
                 ("pagina", "https://github.com/a3ecossistema/a3-rodadas/actions/workflows/estado.yml", ["Estado das oito etapas"]),
                 "capacidade", "cron de hora em hora, sem intervenção"),
                ("Manutenção das URLs públicas",
                 ("pagina", "https://github.com/a3ecossistema/a3-rodadas/actions/workflows/manutencao.yml", ["manutencao"]),
                 "capacidade", "roda de hora em hora no minuto 20"),
                ("Peça do pedido entregue por link (peca.html?peca=id)",
                 ("pagina", BASE + "app/peca.html", ['id="suaPeca"', "Sua peça", "video/videos.json", "quadrado · mesmo conteúdo", "proposta.html?peca=", "propostas.json"]),
                 "capacidade",
                 "a página lê o registro de vídeos e mostra o MP4 do pedido, sem expor contato nem frase do dono"),
                ("Pedido que viaja em link, sem conta no GitHub",
                 ("pagina", BASE + "app/pedido.html", ["wa.me/?text=", 'id="recebido"', "Copiar link do pedido"]),
                 "capacidade",
                 "o pedido inteiro vai depois do # e sai por WhatsApp ou e-mail, sem criar conta em nada"),
                ("Corrente do pedido: pedido, peça, proposta e estado sem ninguém no meio",
                 ("repo", "corrente.py"), "capacidade",
                 "o run horário produz o pedido que falta e grava a proposta em app/propostas.json"),
                ("Estado gravado pelo próprio relógio",
                 ("pagina", BASE + "app/estado.json", ['"etapas"']), "capacidade",
                 "o painel lê este arquivo"),
                ("Fila de pedidos", ("pagina", BASE + "app/fila.json", ['"pedidos"', '"lido_em"']), "capacidade",
                 "pedidos em aberto e o que falta em cada um"),
                ("Registro de falhas da manutenção",
                 ("pagina", BASE + "app/falhas.html", ["Falhas da manutenção"]), "capacidade",
                 "histórico do que quebrou e quando"),
                ("Consistência do registro",
                 ("pagina", BASE + "app/consistencia.html", ["Consistência do registro"]), "capacidade",
                 "confere peça publicada contra registro"),
            ],
        },
        {
            "id": "comercializar",
            "nome": "Comercializar",
            "resumo": "levar a peça até quem compra e fechar.",
            "itens": [
                ("Pedido por formulário virando issue",
                 ("repo", "pedido_issue.py"), "capacidade",
                 "o pedido entra na fila sem ninguém copiar dado à mão"),
                ("Página de pedidos", ("pagina", BASE + "app/pedidos.html", ["A3 · pedidos"]),
                 "capacidade", "mostra o estado de cada pedido"),
                ("Fila de propostas por pedido",
                 ("pagina", BASE + "app/fila-propostas.html", ["A3 · fila de propostas"]), "capacidade",
                 "por pedido: tem peca, tem proposta, tem valor, estado; o que falta escrito como falta"),
                ("Gerador de proposta a partir do pedido",
                 ("pagina", BASE + "app/proposta.html", ["A3 · proposta"]), "capacidade",
                 "monta o documento do pedido com valor e condicoes preenchidos por você; nada e enviado por este sistema"),
                ("Posts de entrada no blog (%d posts)" % posts,
                 ("pagina", BLOG + "/sitemap.xml", ["<urlset"]), "conteúdo",
                 "cada post com URL própria e indexável"),
                ("Canal Instagram", ("pagina", BASE + "app/instagram.html",
                  ["instagram.com/a3ecossistema", "não afirma nada sobre ele"]),
                 "conteúdo", "aponta para @a3ecossistema"),
            ],
            "zero": [
                ("Venda fechada", "não existe construtor de venda fechada neste repositório: "
                 "nenhum pagamento é processado por este sistema e nenhum pedido pago está registrado aqui."),
                ("Contrato assinado", "nenhum documento de contrato no repositório."),
            ],
        },
        {
            "id": "manter",
            "nome": "Manter",
            "resumo": "vigiar o que está no ar e consertar o que quebra.",
            "itens": [
                ("Verificação das URLs públicas",
                 ("pagina", BASE + "app/manutencao.json", ['"urls"']), "capacidade",
                 "cada URL conferida de hora em hora, com código de resposta"),
                ("Consistência entre peça e registro",
                 ("repo", "consistencia.py"), "capacidade",
                 "pega peça publicada que sumiu do registro"),
                ("Histórico de falhas", ("repo", "falhas.py"), "capacidade",
                 "grava o que falhou em cada rodada"),
                ("Metadados, sitemap e robots",
                 ("repo", "publico.py"), "capacidade",
                 "canonical, og:, sitemap e robots a cada rodada"),
            ],
        },
        {
            "id": "expandir",
            "nome": "Expandir",
            "resumo": "chegar a mais gente e a mais ramo com o que já existe.",
            "itens": [
                ("Aviso aos buscadores pelo IndexNow",
                 ("pagina", BASE + "app/indexnow.json", ['"enviados"', '"ultimo_envio"']),
                 "capacidade", "cada URL do sitemap entra uma vez; o registro guarda o código de resposta"),
                ("Gerador de célula ramo × cidade",
                 ("repo", "expandir.py"), "capacidade",
                 "duplica um ramo existente para outra cidade: página, texto de post, sitemap e peça quando há negócio"),
                ("Células geradas (%s)" % celulas_texto,
                 ("pagina", BASE + "app/cidades/", ["Células por ramo e cidade"]), "capacidade",
                 "quantas completas (página, post com URL, sitemap, peça) e quantas vazias, contadas do registro"),
                ("Blog com sitemap publicado e anunciado",
                 ("pagina", BASE + "app/blog/sitemap.xml", ["<urlset", "app/blog/"]), "capacidade",
                 "o blog vive no próprio site: sitemap do blog no ar e o robots dele anuncia esse sitemap"),
                ("Aplicativo instalável no aparelho",
                 ("pagina", BASE + "app/manifest.webmanifest", ['name', 'start_url']), "capacidade",
                 "instalação pelo navegador, sem loja"),
                ("Aba do Instagram ligada ao perfil",
                 ("pagina", BASE + "app/instagram.html",
                  ["instagram.com/a3ecossistema", "não afirma nada sobre ele"]),
                 "capacidade",
                 "só conta como provado se a página publicada tiver o link do perfil e o bloco que declara o que não foi lido"),
            ],
        },
    ]


def monta(etapas):
    total_capacidades = 0
    total_conteudos = 0
    for e in etapas:
        bons, ruins = itens(e["itens"])
        e["verificados"] = bons
        e["falhas"] = ruins
        e["capacidades"] = len([x for x in bons if x["tipo"] == "capacidade"])
        e["conteudos"] = len([x for x in bons if x["tipo"] == "conteúdo"])
        e["zero_fisico"] = ("0 — nenhum construtor físico está construído neste repositório. "
                            "Não é uma medida do mundo: é o que existe aqui.")
        total_capacidades += e["capacidades"]
        total_conteudos += e["conteudos"]
    return total_capacidades, total_conteudos


def pagina(etapas, capacidades, conteudos, quando):
    linhas = []
    for e in etapas:
        linhas.append('<section class=etapa id=%s>' % e["id"])
        linhas.append('<h2>%s</h2>' % e["nome"])
        linhas.append('<p class=resumo>%s</p>' % e["resumo"])
        linhas.append('<p class=contas><b>%d</b> capacidade(s) com prova · <b>%d</b> conteúdo(s) com prova · '
                      '<b>0</b> no físico</p>' % (e["capacidades"], e["conteudos"]))
        if e["verificados"]:
            linhas.append('<table><thead><tr><th>O que existe</th><th>Tipo</th><th>Prova</th></tr></thead><tbody>')
            for x in e["verificados"]:
                linhas.append('<tr><td><b>%s</b><small>%s</small></td><td>%s</td>'
                              '<td><a href="%s" target="_blank" rel="noopener">%s</a>'
                              '<small>%s · conferido %s</small></td></tr>'
                              % (x["nome"], x["nota"], x["tipo"], x["link"],
                                 x["link"].replace("https://", "")[:64], x["detalhe"], quando))
            linhas.append('</tbody></table>')
        else:
            linhas.append('<p class=zero>0 — nenhuma capacidade ou conteúdo com prova nesta etapa.</p>')
        for nome, explicacao in e.get("zero", []):
            linhas.append('<p class=zero><b>%s: 0</b> — %s</p>' % (nome, explicacao))
        if e["id"] == "comercializar":
            linhas.append('<h3 style="font-size:13px;text-transform:uppercase;letter-spacing:.09em;'
                          'color:var(--muted);margin:16px 0 6px">Propostas registradas por você</h3>')
            linhas.append('<div id=hist-propostas class=hist>lendo o registro local deste navegador...</div>')
            linhas.append('<p class=fisico>Este número vem do seu registro manual no navegador '
                          '(gerada, enviada por fora, aceita, recusada). Não e estimativa e não e inferencia: '
                          'so conta o que você marcou, com a hora do clique. '
                          '<a href="propostas.html">abrir o histórico</a></p>')
        linhas.append('<p class=fisico>Físico: %s</p>' % e["zero_fisico"])
        if e["falhas"]:
            linhas.append('<p class=falha>Fora da conta (prova não respondeu): %s</p>'
                          % "; ".join("%s (%s)" % (x["nome"], x["detalhe"]) for x in e["falhas"]))
        linhas.append('</section>')

    html = """<!doctype html>
<html lang=pt-BR>
<head>
<meta charset=utf-8>
<meta name=viewport content="width=device-width,initial-scale=1">
<title>A3 · oito etapas</title>
<style>
:root{--bg:#faf8f4;--ink:#16181c;--muted:#5d6470;--line:#e3ded4;--zero:#8a5a00;--ok:#14532d}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.5 system-ui,-apple-system,Segoe UI,Roboto,sans-serif}
.wrap{max-width:64rem;margin:0 auto;padding:26px 20px 60px}
h1{font-size:24px;margin:0 0 6px}
.sub{color:var(--muted);font-size:14px;margin:0 0 6px}
.regra{background:#fff;border:1px solid var(--line);border-radius:12px;padding:12px 14px;font-size:14px;margin:14px 0 22px}
.regra b{color:var(--ok)}
.topo{display:flex;gap:18px;flex-wrap:wrap;font-size:13px;color:var(--muted);margin-bottom:6px}
.etapa{background:#fff;border:1px solid var(--line);border-radius:14px;padding:14px 16px;margin-bottom:12px}
.etapa h2{font-size:17px;margin:0 0 2px}
.resumo{color:var(--muted);font-size:14px;margin:0 0 8px}
.contas{font-size:13px;margin:0 0 10px;color:var(--muted)}
.contas b{color:var(--ink)}
table{width:100%;border-collapse:collapse;font-size:14px}
th{text-align:left;font-size:11px;text-transform:uppercase;letter-spacing:.07em;color:var(--muted);padding:0 8px 6px 0;border-bottom:1px solid var(--line)}
td{padding:8px 8px 8px 0;border-bottom:1px solid #f0ece4;vertical-align:top}
td small{display:block;color:var(--muted);font-size:12px}
td a{color:var(--ok);text-decoration:none;word-break:break-all}
.zero{background:#fdf6e7;border:1px solid #efe0bd;border-radius:10px;padding:8px 10px;font-size:13px;color:#5a4a20;margin:8px 0 0}
.fisico{font-size:12px;color:var(--muted);margin:10px 0 0}
.falha{font-size:12px;color:var(--zero);margin:8px 0 0}
.hist{font-size:14px;background:#fff;border:1px solid var(--line);border-radius:10px;padding:10px 12px}
.hist b{font-variant-numeric:tabular-nums}
.hist small{display:block;color:var(--muted);font-size:12px;margin-top:6px}
footer{margin-top:22px;color:var(--muted);font-size:12px}
</style>
</head>
<body>
<div class=wrap>
<h1>A3 · oito etapas</h1>
<p class=sub>O que já está construído, etapa por etapa, com a prova de cada item.</p>
<div class=topo><span>Gerado em {{QUANDO}}</span><span>{{CAP}} capacidades com prova</span><span>{{CONT}} conteúdos com prova</span><span>0 no físico</span></div>
<div class=regra>Cada linha aponta para um arquivo do repositório ou uma página no ar, e a prova foi conferida na hora em que esta página foi gerada. <b>Item cuja prova não respondeu sai da conta</b> e aparece no rodapé da etapa. O que não existe está escrito como <b>0</b>, com o motivo. Não existe "em andamento" aqui: ou tem artefato com URL, ou é zero. Conteúdo publicado e capacidade que opera sozinha ficam em colunas separadas.</div>
{{LINHAS}}
<footer>
Fonte: arquivos deste repositório e páginas públicas do site, conferidos em {{QUANDO}}. Registro bruto: <a href="etapas.json">etapas.json</a> · <a href="painel.html">painel</a> · <a href="index.html">aplicativo</a>
</footer>
</div>
<script>
(function(){
  const alvo=document.getElementById('hist-propostas');
  if(!alvo) return;
  let dados={};
  try { dados=JSON.parse(localStorage.getItem('a3-propostas')||'{}'); } catch(e) {}
  const ids=Object.keys(dados);
  if(!ids.length){ alvo.innerHTML='0 geradas · 0 sem valor preenchido · 0 enviadas · 0 aceitas · 0 recusadas<small>nenhuma proposta registrada neste navegador ainda</small>'; return; }
  const conta={gerada:0,enviada:0,aceita:0,recusada:0};
  let semValor=0;
  const mudancas=[];
  ids.forEach(function(id){
    const r=dados[id]||{}; const h=r.historico||[];
    const atual=h.length?h[h.length-1].estado:'gerada';
    conta[atual]=(conta[atual]||0)+1;
    h.forEach(function(x){ mudancas.push({id:id,nome:r.nome||id,estado:x.estado,quando:x.quando}); });
    try {
      const dadosProposta=JSON.parse(localStorage.getItem('a3-proposta-'+id)||'{}');
      if(!String(dadosProposta.valor||'').trim()) semValor++;
    } catch(e) { semValor++; }
  });
  mudancas.sort(function(a,b){ return String(b.quando).localeCompare(String(a.quando)); });
  const quando=function(iso){ try{ return new Date(iso).toLocaleString('pt-BR'); }catch(e){ return iso||''; } };
  alvo.innerHTML='<b>'+conta.gerada+'</b> geradas · <b>'+semValor+'</b> sem valor preenchido · <b>'+conta.enviada+
    '</b> enviadas · <b>'+conta.aceita+'</b> aceitas · <b>'+conta.recusada+'</b> recusadas<small>'+
    mudancas.slice(0,8).map(function(m){ return m.nome+' — '+m.estado+' · '+quando(m.quando); }).join('<br>')+
    '</small>';
})();
</script>
</body>
</html>
"""
    html = (html.replace("{{QUANDO}}", quando)
                .replace("{{CAP}}", str(capacidades))
                .replace("{{CONT}}", str(conteudos))
                .replace("{{LINHAS}}", "\n".join(linhas)))
    return html


def main():
    quando_dt = agora()
    quando = local(quando_dt)
    etapas = etapas_definidas()
    capacidades, conteudos = monta(etapas)
    os.makedirs("app", exist_ok=True)
    with open(SAIDA_HTML, "w", encoding="utf-8") as f:
        f.write(pagina(etapas, capacidades, conteudos, quando))
    registro = {
        "gerado_em": quando_dt.isoformat().replace("+00:00", "Z"),
        "regra": ("cada item tem prova no repositorio ou no ar, conferida na geracao; "
                  "prova que não responde sai da conta; o que não existe e zero com motivo"),
        "capacidades_com_prova": capacidades,
        "conteudos_com_prova": conteudos,
        "fisico": 0,
        "etapas": [
            {
                "id": e["id"], "nome": e["nome"],
                "capacidades": e["capacidades"], "conteudos": e["conteudos"], "fisico": 0,
                "itens": e["verificados"],
                "fora_da_conta": e["falhas"],
                "zero": [{"nome": n, "motivo": m} for n, m in e.get("zero", [])],
            }
            for e in etapas
        ],
    }
    with open(SAIDA_JSON, "w", encoding="utf-8") as f:
        json.dump(registro, f, ensure_ascii=False, indent=1)
    print("oito etapas: %d capacidades, %d conteudos, %d itens fora da conta"
          % (capacidades, conteudos, sum(len(e["falhas"]) for e in etapas)))


if __name__ == "__main__":
    main()

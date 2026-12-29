import json, os, re, ssl, time, urllib.request, urllib.error
from datetime import datetime, timezone

BASE = "https://a3ecossistema.github.io/a3-rodadas/"
BLOG = "https://a3ecossistema.blogspot.com"
ACERVO = BLOG + "/p/todas-as-publicacoes.html"
KLEAP = "https://a3ecossistema.kleap.io/oque-existe/"
KLEAP_HOME = "https://a3ecossistema.kleap.io/"
UA = {"User-Agent": "A3-manutencao/1.0 (+https://a3ecossistema.github.io/a3-rodadas/app/manutencao.html)"}
CTX = ssl.create_default_context()
TENTATIVAS = 3
LIMITE_SEGUNDOS = 330      # teto de tempo da passada
MAX_RITMO = 12             # acima disso, o servidor esta barrando: para de insistir
LIMITE = (429, 503)
ESPERA = {429: 10, 503: 6}

def pega(url, timeout=25):
    inicio = time.time()
    for tentativa in range(1, TENTATIVAS + 1):
        try:
            # ritmo lento no Blogger: ele responde 429 quando recebe muitas seguidas
            if "blogspot.com" in url:
                time.sleep(0.8)
            req = urllib.request.Request(url, headers=UA, method="GET")
            with urllib.request.urlopen(req, timeout=timeout, context=CTX) as r:
                corpo = r.read()
                ms = int((time.time() - inicio) * 1000)
                texto = None
                ct = (r.headers.get("Content-Type") or "")
                if "text" in ct or "json" in ct or "xml" in ct:
                    texto = corpo.decode("utf-8", "replace")
                return (r.status, ms, len(corpo), texto, None)
        except urllib.error.HTTPError as e:
            if e.code in LIMITE and tentativa < TENTATIVAS:
                time.sleep(ESPERA.get(e.code, 6) * tentativa)
                continue
            ms = int((time.time() - inicio) * 1000)
            return (e.code, ms, 0, None, "HTTP %s" % e.code)
        except Exception as e:
            if tentativa == TENTATIVAS:
                ms = int((time.time() - inicio) * 1000)
                return (0, ms, 0, None, type(e).__name__)
            time.sleep(2)
    return (0, 0, 0, None, "falha")

def urls_do_videos():
    out = []
    caminho = "app/video/videos.json"
    if not os.path.exists(caminho):
        return out
    dados = json.load(open(caminho, encoding="utf-8"))
    for v in dados.get("videos", []):
        if v.get("arquivo"):
            out.append(("video", v["arquivo"]))
        if v.get("poster"):
            out.append(("poster", v["poster"]))
        if v.get("post"):
            out.append(("post do video", v["post"]))
    return out

def urls_do_acervo(texto):
    out = []
    if not texto:
        return out
    vistos = set()
    for m in re.finditer(r'href="(https://a3ecossistema\.blogspot\.com/20\d\d/\d\d/[^"#?]+\.html)"', texto):
        u = m.group(1)
        if u in vistos:
            continue
        vistos.add(u)
        out.append(("post do blog", u))
    return out

def conferir_registro():
    """Confere o videos.json contra os arquivos do repositorio.

    Pega o que a checagem de URL nao pega: entrada apontando para arquivo que nao
    existe, arquivo publicado sem entrada, poster faltando e peca sem fundo nenhum.
    """
    problemas = []
    caminho = "app/video/videos.json"
    if not os.path.exists(caminho):
        return {"entradas": 0, "arquivos": 0,
                "problemas": [{"tipo": "registro ausente", "id": "",
                               "detalhe": "app/video/videos.json nao existe"}]}
    try:
        dados = json.load(open(caminho, encoding="utf-8"))
    except Exception as e:
        return {"entradas": 0, "arquivos": 0,
                "problemas": [{"tipo": "registro ilegivel", "id": "",
                               "detalhe": "%s: %s" % (type(e).__name__, e)}]}
    arquivos = sorted(f for f in os.listdir("app/video") if f.endswith(".mp4")) if os.path.isdir("app/video") else []
    registrados = set()
    entradas = 0
    for v in dados.get("videos", []):
        vid = v.get("id") or ""
        entradas += 1
        registrados.add("%s.mp4" % vid)
        arquivo = "app/video/%s.mp4" % vid
        if not os.path.exists(arquivo):
            problemas.append({"tipo": "entrada sem arquivo", "id": vid,
                              "detalhe": "videos.json lista %s, mas %s nao existe" % (vid, arquivo)})
        poster = v.get("poster") or ""
        if "/app/" in poster:
            rel = "app/" + poster.split("/app/")[-1]
            if not os.path.exists(rel):
                problemas.append({"tipo": "poster sem arquivo", "id": vid,
                                  "detalhe": "poster %s nao existe" % rel})
        # a regra de fundo vale para as pecas do gerador atual; as pecas antigas do blog
        # (versao tecnica menor) usam outro caminho de fundo e nao entram nesta conta
        if (v.get("versao_tecnica") or 0) >= 8:
            tem_fundo = (bool(v.get("tem_imagem")) or bool(v.get("fundo_gerado"))
                         or bool((v.get("foto") or {}).get("usada"))
                         or os.path.exists("promo/fundos/%s.jpg" % vid))
            if not tem_fundo:
                problemas.append({"tipo": "peca sem fundo", "id": vid,
                                  "detalhe": "nem foto do negocio nem fundo gerado"})
    for a in arquivos:
        if a not in registrados:
            problemas.append({"tipo": "arquivo sem entrada", "id": a[:-4],
                              "detalhe": "app/video/%s nao esta no videos.json" % a})
    return {"entradas": entradas, "arquivos": len(arquivos), "problemas": problemas}


def main():
    agora = datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")
    anterior = {}
    if os.path.exists("app/manutencao.json"):
        try:
            anterior = json.load(open("app/manutencao.json", encoding="utf-8"))
        except Exception:
            anterior = {}
    abertas_antes = {f["url"]: f for f in anterior.get("falhas_abertas", [])}
    resolvidas_antes = anterior.get("resolvidas", [])[-200:]

    alvos = [
        ("pagina do app", BASE + "app/"),
        ("pagina do app", BASE + "app/index.html"),
        ("pagina do app", BASE + "app/painel.html"),
        ("pagina do app", BASE + "app/estado.html"),
        ("pagina do app", BASE + "app/galeria.html"),
        ("pagina do app", BASE + "app/pedidos.html"),
        ("pagina do app", BASE + "app/peca.html"),
        ("pagina do app", BASE + "app/pedido.html"),
        ("dado do app", BASE + "app/data.json"),
        ("dado do app", BASE + "app/estado.json"),
        ("dado do app", BASE + "app/video/videos.json"),
        ("dado do app", BASE + "app/manifest.webmanifest"),
        ("espelho no Kleap", KLEAP),
        ("site no Kleap", KLEAP_HOME),
        ("acervo do blog", ACERVO),
        ("indice do blog", BLOG + "/"),
    ]
    alvos += urls_do_videos()

    status, ms, tam, texto, erro = pega(ACERVO)
    acervo = {"tipo": "acervo do blog", "url": ACERVO, "status": status, "ms": ms, "bytes": tam, "erro": erro}
    alvos += urls_do_acervo(texto)

    vistos = set()
    lista = []
    inicio_passada = time.time()
    ritmados = 0
    parou_por_tempo = False
    parou_por_ritmo = False
    for tipo, url in alvos:
        if url in vistos:
            continue
        vistos.add(url)
        if url == ACERVO:
            lista.append(acervo)
            continue
        if not parou_por_tempo and not parou_por_ritmo:
            if time.time() - inicio_passada > LIMITE_SEGUNDOS:
                parou_por_tempo = True
            elif ritmados >= MAX_RITMO:
                parou_por_ritmo = True
        if parou_por_tempo or parou_por_ritmo:
            motivo = ("tempo da passada esgotado" if parou_por_tempo
                      else "servidor barrando por ritmo")
            lista.append({"tipo": tipo, "url": url, "status": 0, "ms": 0, "bytes": 0,
                          "erro": "nao verificado nesta passada: " + motivo})
            continue
        st, ms2, tam2, _t, er = pega(url)
        if st in LIMITE:
            ritmados += 1
        lista.append({"tipo": tipo, "url": url, "status": st, "ms": ms2, "bytes": tam2, "erro": er})

    falhas_abertas = []
    resolvidas = list(resolvidas_antes)
    republicar = []
    indeterminadas = []
    for item in lista:
        url = item["url"]
        if item["status"] == 0 and "nao verificado nesta passada" in (item.get("erro") or ""):
            item["ok"] = None
            item["situacao"] = item["erro"]
            indeterminadas.append(item)
            if url in abertas_antes:
                falhas_abertas.append(abertas_antes[url])
            continue
        if item["status"] in LIMITE:
            # o servidor recusou por ritmo: nao e queda, e falta de resposta
            item["ok"] = None
            item["situacao"] = "limite de ritmo do servidor; verifica de novo na proxima passada"
            indeterminadas.append(item)
            if url in abertas_antes:
                falhas_abertas.append(abertas_antes[url])
            continue
        ok = item["status"] == 200 and item["bytes"] > 0
        item["ok"] = ok
        if ok:
            if url in abertas_antes:
                resolvidas.append({"url": url, "tipo": item["tipo"],
                                   "caiu_em": abertas_antes[url].get("caiu_em"),
                                   "voltou_em": agora})
            continue
        caiu_em = abertas_antes.get(url, {}).get("caiu_em", agora)
        registro = {"tipo": item["tipo"], "url": url, "status": item["status"],
                    "erro": item["erro"], "caiu_em": caiu_em, "verificado_em": agora}
        caminho = None
        if url.startswith(BASE):
            rel = url[len(BASE):]
            if os.path.exists(rel) and os.path.isfile(rel):
                caminho = rel
        if caminho:
            registro["origem_no_repositorio"] = caminho
            registro["acao"] = "republicar"
            republicar.append(caminho)
        else:
            registro["acao"] = "falha aberta"
        registro["republicado"] = bool(abertas_antes.get(url, {}).get("republicado")) or False
        falhas_abertas.append(registro)

    estado = {
        "gerado_em": agora,
        "regra": "Toda URL publica da A3 e verificada. Falha entra na lista com a data em que caiu e so sai quando a URL voltar.",
        "total": len(lista),
        "ok": sum(1 for i in lista if i["ok"]),
        "sem_resposta_por_ritmo": len(indeterminadas),
        "falhas": len(falhas_abertas),
        "falhas_abertas": falhas_abertas,
        "resolvidas": resolvidas[-200:],
        "republicar": sorted(set(republicar)),
        "urls": lista,
    }
    consistencia = conferir_registro()
    estado["consistencia"] = consistencia

    json.dump(estado, open("app/manutencao.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    L = []
    L.append("<!doctype html><html lang=pt-BR><meta charset=utf-8>")
    L.append("<meta name=viewport content='width=device-width,initial-scale=1'>")
    L.append("<title>Manutencao A3</title>")
    L.append("<style>body{font:16px/1.5 system-ui,sans-serif;max-width:62rem;margin:2rem auto;padding:0 1rem;color:#111}"
             "table{border-collapse:collapse;width:100%;margin:1rem 0}th,td{text-align:left;padding:.35rem .5rem;border-bottom:1px solid #ddd;font-size:.92rem}"
             ".n{text-align:right}.falha{background:#fff1f0}.ok{color:#0a7a33}.ruim{color:#b00020}code{font-size:.85em}</style>")
    L.append("<h1>Manutencao A3</h1>")
    L.append("<p>Verificacao automatica de todas as URLs publicas. Roda no relogio do GitHub Actions, sem agente acordado. Ultima passada: <b>%s</b>.</p>" % agora)
    L.append("<p>%d URLs verificadas, <b>%d no ar</b>, <b>%d com falha</b>, <b>%d sem resposta por limite de ritmo do servidor</b>.</p>" % (len(lista), estado["ok"], len(falhas_abertas), len(indeterminadas)))
    L.append("<h2>Falhas abertas (%d)</h2>" % len(falhas_abertas))
    if falhas_abertas:
        L.append("<table><tr><th>URL</th><th>Tipo</th><th>Status</th><th>Caiu em</th><th>Acao</th></tr>")
        for f in sorted(falhas_abertas, key=lambda x: x["caiu_em"]):
            L.append("<tr class=falha><td><a href='%s'>%s</a></td><td>%s</td><td class=ruim>%s</td><td>%s</td><td>%s</td></tr>"
                     % (f["url"], f["url"], f["tipo"], f["status"] or f["erro"], f["caiu_em"], f["acao"]))
        L.append("</table>")
    else:
        L.append("<p class=ok>Nenhuma falha aberta nesta passada.</p>")
    L.append("<h2>Consistencia do registro (%d problemas)</h2>" % len(consistencia["problemas"]))
    L.append("<p>%d entradas no videos.json, %d arquivos MP4 em app/video. A checagem pega entrada sem arquivo, arquivo sem entrada, poster faltando e peca sem fundo.</p>"
             % (consistencia["entradas"], consistencia["arquivos"]))
    if consistencia["problemas"]:
        L.append("<table><tr><th>Tipo</th><th>Peca</th><th>Detalhe</th></tr>")
        for p in consistencia["problemas"]:
            L.append("<tr class=falha><td>%s</td><td>%s</td><td>%s</td></tr>" % (p["tipo"], p["id"], p["detalhe"]))
        L.append("</table>")
    else:
        L.append("<p class=ok>Registro e arquivos batem: toda entrada tem arquivo, todo arquivo tem entrada.</p>")
    if resolvidas:
        L.append("<h2>Voltaram ao ar (%d)</h2>" % len(resolvidas[-40:]))
        L.append("<table><tr><th>URL</th><th>Caiu em</th><th>Voltou em</th></tr>")
        for r in resolvidas[-40:]:
            L.append("<tr><td><a href='%s'>%s</a></td><td>%s</td><td>%s</td></tr>"
                     % (r["url"], r["url"], r.get("caiu_em"), r.get("voltou_em")))
        L.append("</table>")
    L.append("<h2>Todas as URLs (%d)</h2>" % len(lista))
    L.append("<table><tr><th>URL</th><th>Tipo</th><th class=n>Status</th><th class=n>ms</th><th class=n>bytes</th></tr>")
    for i in sorted(lista, key=lambda x: (x["ok"], x["tipo"], x["url"])):
        L.append("<tr class='%s'><td><a href='%s'>%s</a></td><td>%s</td><td class=n>%s</td><td class=n>%s</td><td class=n>%s</td></tr>"
                 % ("" if i["ok"] else "falha", i["url"], i["url"], i["tipo"], i["status"], i["ms"], i["bytes"]))
    L.append("</table>")
    L.append("<p><a href='manutencao.json'>manutencao.json</a> - <a href='./'>app</a> - <a href='estado.html'>estado</a></p>")
    open("app/manutencao.html", "w", encoding="utf-8").write("\n".join(L))

    print("consistencia: %d problemas em %d entradas" % (len(consistencia["problemas"]), consistencia["entradas"]))
    print("URLs: %d | ok: %d | falhas: %d | sem resposta: %d | republicar: %d" % (len(lista), estado["ok"], len(falhas_abertas), len(indeterminadas), len(estado["republicar"])))
    for f in falhas_abertas:
        print("FALHA", f["status"], f["url"], f["acao"])

def executa():
    """Roda a passada. Se algo inesperado estourar, registra no estado e nao deixa o estado velho."""
    try:
        main()
    except Exception as e:
        import traceback
        traceback.print_exc()
        try:
            d = json.load(open("app/manutencao.json", encoding="utf-8"))
        except Exception:
            d = {}
        d["erro_fatal"] = "%s: %s" % (type(e).__name__, e)
        d["erro_fatal_em"] = datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")
        json.dump(d, open("app/manutencao.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        print("ERRO FATAL registrado no estado:", d["erro_fatal"])

if __name__ == "__main__":
    executa()

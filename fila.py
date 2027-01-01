#!/usr/bin/env python3
"""Fila de pedidos: app/fila.html (+ app/fila.json).

Le as issues do repositorio publico pela API publica do GitHub, sem token, e
cruza com o registro de pecas (app/video/videos.json) para saber qual pedido
ja virou peca. Nao promete nada: pedido sem peca aparece como pendente, com o
motivo. Se a leitura da API falhar, a pagina diz que nao conseguiu ler, quando
tentou e qual foi o erro, e mostra a ultima leitura boa com a data dela.

Regra: nada e marcado como concluido sem uma peca no registro que case com o
pedido.
"""
import json
import os
import re
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone, timedelta

REPO = "a3ecossistema/a3-rodadas"
BASE = "https://a3ecossistema.github.io/a3-rodadas/"  # endereco publico do site
API = os.environ.get("A3_FILA_API") or "https://api.github.com/repos/%s/issues?state=all&per_page=100" % REPO
REGISTRO = "app/video/videos.json"
SAIDA = "app/fila.html"
SNAPSHOT = "app/fila.json"
FUSO = timezone(timedelta(hours=-3))
DONO = "a3ecossistema"  # so pedido do dono gera peca automaticamente
CAMPOS = [
    ("Negócio", "nome"),
    ("Serviço", "servico"),
    ("Cidade", "cidade"),
    ("Frase falada", "fala"),
    ("Contato", "contato"),
]


def esc(t):
    return (str(t or "").replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;").replace('"', "&quot;"))


def norm(t):
    s = "".join(c for c in unicodedata.normalize("NFD", str(t or "")) if unicodedata.category(c) != "Mn")
    return re.sub(r"[^a-z0-9]+", " ", s.lower()).strip()


def quando(iso):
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
    d = quando(iso)
    return d.astimezone(FUSO).strftime("%d/%m %H:%M") if d else "—"


def idade(iso, agora):
    d = quando(iso)
    if not d:
        return "—"
    minutos = int((agora - d).total_seconds() // 60)
    if minutos < 60:
        return "%d min" % max(0, minutos)
    horas = minutos // 60
    if horas < 48:
        return "%d h" % horas
    return "%d dias" % (horas // 24)


def minutos_entre(inicio, fim):
    """Minutos medidos entre dois horários do registro; None quando falta um."""
    a, b = quando(inicio), quando(fim)
    if not a or not b:
        return None
    return max(0, int((b - a).total_seconds() // 60))


def mediana(valores):
    vals = sorted(v for v in valores if v is not None)
    if not vals:
        return None
    meio = len(vals) // 2
    return vals[meio] if len(vals) % 2 else (vals[meio - 1] + vals[meio]) // 2


def ler_api():
    """Devolve (issues, erro). erro None quando a leitura deu certo."""
    pedido = urllib.request.Request(API, headers={
        "Accept": "application/vnd.github+json",
        "User-Agent": "a3-fila-de-pedidos",
    })
    try:
        with urllib.request.urlopen(pedido, timeout=25) as r:
            dados = json.loads(r.read().decode("utf-8"))
        if not isinstance(dados, list):
            return None, "resposta da API nao e uma lista"
        # a API devolve pull requests na mesma lista; pedido e issue sem pull_request.
        # issue de registro de venda (bloco a3-registro) e registro interno, nao pedido.
        return [i for i in dados
                if "pull_request" not in i and "a3-registro" not in (i.get("body") or "")], None
    except urllib.error.HTTPError as e:
        extra = ""
        try:
            extra = e.headers.get("X-RateLimit-Remaining") or ""
        except Exception:
            pass
        return None, "HTTP %s%s" % (e.code, (" (limite de leituras: restam %s)" % extra) if extra else "")
    except Exception as e:
        return None, "falha de rede: %s" % e


def ler_pecas():
    try:
        d = json.load(open(REGISTRO, encoding="utf-8"))
        return [v for v in d.get("videos", []) if v.get("origem") == "formulario"]
    except Exception:
        return []


def campos_do_corpo(corpo):
    achados = {}
    for linha in str(corpo or "").splitlines():
        m = re.match(r"\s*([^:]+):\s*(.*)", linha)
        if not m:
            continue
        rotulo, valor = m.group(1).strip(), m.group(2).strip()
        for nome, chave in CAMPOS:
            if norm(rotulo) == norm(nome):
                achados[chave] = valor
    return achados


def main():
    agora = datetime.now(timezone.utc)
    tentativa = agora.isoformat().replace("+00:00", "Z")
    issues, erro = ler_api()
    pecas = ler_pecas()

    anterior = {}
    try:
        anterior = json.load(open(SNAPSHOT, encoding="utf-8"))
    except Exception:
        anterior = {}

    if issues is None:
        # sem leitura: usa a ultima boa, marcada como antiga
        itens = anterior.get("pedidos") or []
        lido_em = anterior.get("lido_em")
        falhou = True
        if not os.path.exists(SNAPSHOT):
            # garante o arquivo para o passo de commit nao falhar no primeiro dia
            json.dump({"lido_em": None, "repo": REPO, "pedidos": []},
                      open(SNAPSHOT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    else:
        itens = []
        for i in issues:
            campos = campos_do_corpo(i.get("body"))
            alvo = norm(campos.get("nome") or i.get("title") or "")
            peca = None
            for v in pecas:
                e = v.get("entrada") or {}
                if norm(e.get("nome")) and norm(e.get("nome")) == alvo:
                    peca = v
                    break
            if not peca:
                for v in pecas:
                    e = v.get("entrada") or {}
                    if norm(e.get("nome")) and norm(e.get("nome")) in norm(i.get("title")):
                        peca = v
                        break
            faltam = [rotulo for rotulo, chave in CAMPOS[:4] if not campos.get(chave) or campos.get(chave) == "(falta)"]
            estado = None
            if estado:
                pass
            elif i.get("state") == "closed":
                estado = "encerrado"
                motivo = "issue fechada sem peça gerada"
            elif faltam:
                estado = "pendente"
                motivo = "faltam campos: " + ", ".join(faltam)
            else:
                estado = "pendente"
                motivo = "na fila, ainda sem peça gerada"
            autor = ((i.get("user") or {}).get("login") or "").strip()
            if peca and estado != "encerrado":
                # entregue vence peça: issue fechada é o pedido que já foi mandado
                estado = "peca"
                motivo = None
            elif peca and estado == "encerrado":
                motivo = "peça entregue; issue fechada"
            elif autor and autor.lower() != DONO:
                estado = "aguardando"
                motivo = "aberto por %s; pedido de terceiro aguarda aprovacao do dono" % autor
            itens.append({
                "numero": i.get("number"),
                "autor": autor,
                "titulo": i.get("title"),
                "url": i.get("html_url"),
                "criado_em": i.get("created_at"),
                "estado_issue": i.get("state"),
                "fechado_em": i.get("closed_at"),
                "campos": {k: campos.get(k) for _, k in CAMPOS},
                "estado": estado,
                "motivo": motivo,
                "peca": ({"id": peca.get("id"), "arquivo": peca.get("arquivo"),
                          "quadrado": (peca.get("quadrado") or {}).get("arquivo"),
                          "gerado_em": peca.get("gerado_em")} if peca else None),
            })
        itens.sort(key=lambda x: x.get("criado_em") or "", reverse=True)
        lido_em = tentativa
        falhou = False
        json.dump({"lido_em": lido_em, "repo": REPO, "pedidos": itens},
                  open(SNAPSHOT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    com_peca = [p for p in itens if p["estado"] == "peca"]
    pendentes = [p for p in itens if p["estado"] == "pendente"]
    encerrados = [p for p in itens if p["estado"] == "encerrado"]
    aguardando = [p for p in itens if p["estado"] == "aguardando"]

    L = []
    L.append("<!doctype html><html lang=pt-BR><meta charset=utf-8>")
    L.append("<meta name=viewport content='width=device-width,initial-scale=1'>")
    L.append("<title>Fila de pedidos · A3</title>")
    L.append("<style>body{font:16px/1.55 system-ui,-apple-system,Segoe UI,Roboto,sans-serif;max-width:64rem;margin:0 auto;"
             "padding:28px 20px 70px;color:#111;background:#fff}"
             "h1{font-size:26px;margin:0 0 6px}h2{font-size:13px;text-transform:uppercase;letter-spacing:.1em;color:#666;margin:28px 0 8px}"
             ".sub{color:#555;margin:0 0 18px}.cartoes{display:grid;gap:12px;grid-template-columns:repeat(auto-fit,minmax(150px,1fr))}"
             ".cartao{border:1px solid #ddd;border-radius:12px;padding:12px 14px}.cartao b{display:block;font-size:22px}"
             ".cartao span{font-size:12px;color:#666}"
             "table{border-collapse:collapse;width:100%;margin:8px 0}th,td{text-align:left;padding:.4rem .5rem;border-bottom:1px solid #eee;font-size:.92rem;vertical-align:top}"
             ".alerta{border:1px solid #d9a3a3;background:#fff4f4;border-radius:10px;padding:12px 14px;margin:12px 0}"
             ".tag{display:inline-block;font-size:11px;padding:2px 8px;border-radius:999px;border:1px solid #ccc;color:#555}"
             ".tag.ok{border-color:#2f5c3f;color:#256b3d}.tag.nao{border-color:#a35b4b;color:#8c3a28}.tag.info{border-color:#2f3f5c;color:#2b4a7a}"
             "code{font-size:.85em}</style>")
    L.append("<h1>Fila de pedidos</h1>")
    if falhou:
        L.append("<div class=alerta><b>Não consegui ler a API do GitHub.</b> Tentativa: %s. Motivo: %s.%s</div>" % (
            local(tentativa), esc(erro),
            (" Abaixo está a última leitura boa, de %s, que pode estar desatualizada." % local(lido_em)) if lido_em else " Não há leitura anterior para mostrar."))
    else:
        L.append("<p class=sub>Pedidos que chegaram como issue no repositório público, cruzados com o registro de peças."
                 " Última leitura da API: <b>%s</b>.</p>" % local(lido_em))

    L.append("<div class=cartoes>")
    L.append("<div class=cartao><b>%d</b><span>pedidos recebidos</span></div>" % len(itens))
    L.append("<div class=cartao><b>%d</b><span>com peça gerada</span></div>" % len(com_peca))
    L.append("<div class=cartao><b>%d</b><span>pendentes</span></div>" % len(pendentes))
    L.append("<div class=cartao><b>%d</b><span>aguardando aprovação</span></div>" % len(aguardando))
    L.append("<div class=cartao><b>%d</b><span>encerrados sem peça</span></div>" % len(encerrados))
    latencias = [minutos_entre(p.get("criado_em"), (p.get("peca") or {}).get("gerado_em")) for p in com_peca]
    med = mediana(latencias)
    L.append("<div class=cartao><b>%s</b><span>mediana do pedido à peça (%d medidos)</span></div>"
             % (("%d min" % med) if med is not None else "n/d", len([v for v in latencias if v is not None])))
    L.append("</div>")

    de_teste = [p for p in itens
                if "teste" in (((p.get("titulo") or "") + " " + ((p.get("campos") or {}).get("nome") or "")).lower())]
    L.append("<h2>Pedidos (%d)%s</h2>" % (len(itens),
             (" · %d de teste, fora da conta de pedido real" % len(de_teste)) if de_teste else ""))
    if itens:
        L.append("<table><tr><th>Pedido</th><th>Entrou</th><th>Espera</th><th>Do pedido à peça</th><th>Estado</th><th>Peça</th></tr>")
        for p in itens:
            if p["estado"] == "peca":
                tag = "<span class='tag ok'>peça gerada</span>"
            elif p["estado"] == "aguardando":
                tag = "<span class='tag info'>aguardando aprovação</span>"
            elif p["estado"] == "encerrado":
                tag = "<span class='tag nao'>encerrado</span>"
            else:
                tag = "<span class='tag'>pendente</span>"
            # pedido de teste não pode ser confundido com pedido de cliente
            nome_do_pedido = ((p.get("titulo") or "") + " " + ((p.get("campos") or {}).get("nome") or "")).lower()
            if "teste" in nome_do_pedido:
                tag += " <span class='tag' style='background:#3a2f18;color:#e0c07a'>teste, não é pedido real</span>"
            motivo = ("<br><span style='color:#8c3a28;font-size:12px'>%s</span>" % esc(p["motivo"])) if p.get("motivo") else ""
            if p["estado"] not in ("peca", "encerrado"):
                # pedido sem peça: a rodada horária produz, ou dá para disparar agora
                motivo += ("<br><span style='font-size:12px;color:#5d6470'>a peça sai na próxima rodada (até 60 min) · "
                           "<a href='https://github.com/a3ecossistema/a3-rodadas/actions/workflows/estado.yml'>produzir agora</a></span>")
            if p["estado"] == "peca" and p.get("url"):
                motivo += ("<br><span style='font-size:12px;color:#5d6470'>peça pronta não é entrega: "
                           "<a href='%s'>fechar a issue</a> quando você mandar para o cliente</span>" % esc(p["url"]))
            peca = p.get("peca") or {}
            if peca.get("arquivo"):
                alvo = "<a href='%s'>vertical</a>" % esc(peca["arquivo"])
                if peca.get("quadrado"):
                    alvo += " · <a href='%s'>quadrado</a>" % esc(peca["quadrado"])
                if peca.get("id"):
                    # o caminho de entrega inteiro em três cliques: ver a peça, ver a proposta, mandar
                    pid = esc(peca["id"])
                    alvo += " · <a href='peca.html?peca=%s'>página da peça</a>" % pid
                    alvo += " · <a href='proposta.html?peca=%s'>proposta</a>" % pid
                    msg = ("Sua peça está pronta: %sapp/peca.html?peca=%s" % (BASE, pid))
                    texto = esc(urllib.parse.quote(msg, safe=""))
                    # se o pedido trouxe telefone, o WhatsApp já abre na conversa certa
                    digitos = re.sub(r"\D", "", ((p.get("campos") or {}).get("contato") or ""))
                    if 10 <= len(digitos) <= 13:
                        if not digitos.startswith("55"):
                            digitos = "55" + digitos
                        alvo += (" · <a href='https://wa.me/%s?text=%s' target='_blank' rel='noopener'>mandar no WhatsApp</a>"
                                 % (esc(digitos), texto))
                    else:
                        alvo += (" · <a href='https://wa.me/?text=%s' target='_blank' rel='noopener'>mandar (escolher contato)</a>"
                                 % texto)
            else:
                alvo = "—"
            campos = p.get("campos") or {}
            detalhe = " · ".join([esc(campos.get("nome") or p.get("titulo")),
                                  esc(campos.get("cidade") or "cidade não informada")])
            lat = minutos_entre(p.get("criado_em"), (p.get("peca") or {}).get("gerado_em"))
            L.append("<tr><td><a href='%s'>#%s</a> %s</td><td>%s</td><td>%s</td><td>%s</td><td>%s%s</td><td>%s</td></tr>" % (
                esc(p.get("url")), esc(p.get("numero")), detalhe,
                local(p.get("criado_em")), idade(p.get("criado_em"), agora),
                ("%d min" % lat) if lat is not None else "—", tag, motivo, alvo))
        L.append("</table>")
        L.append("<p style='color:#666;font-size:13px;margin-top:10px'>A conta de encerrado sai do estado da issue:"
                 " pedido com peça continua aberto até você mandar a peça e fechar a issue. Fechada, ele sai da fila"
                 " ativa e o cliente deixa de aparecer como pendente.</p>")
    elif falhou:
        L.append("<p>Sem dados para mostrar: a leitura falhou e não há leitura anterior guardada.</p>")
    else:
        L.append("<p>Nenhum pedido recebido até agora. A página lê as issues do repositório público a cada rodada;"
                 " quando o primeiro pedido entrar, ele aparece aqui.</p>")

    L.append("<p style='color:#666;font-size:13px;margin-top:24px'>Fonte: API pública do GitHub (%s), sem token, e o"
             " registro de peças do repositório. Pedido só aparece como concluído quando existe uma peça no registro"
             " com o mesmo nome de negócio; sem isso ele fica pendente com o motivo. Horários em Brasília (UTC−3).</p>" % esc(REPO))
    L.append("<p style='font-size:13px'><a href='pedido.html'>montar um pedido</a> · <a href='pedidos.html'>pedidos já feitos</a> · <a href='proposta.html'>proposta</a> · "
             "<a href='galeria.html'>galeria</a> · <a href='./'>app</a></p>")
    open(SAIDA, "w", encoding="utf-8").write("\n".join(L))
    print("fila: %d pedidos, %d com peca, %d pendentes, %d encerrados%s" % (
        len(itens), len(com_peca), len(pendentes), len(encerrados),
        (" | FALHA na leitura: " + str(erro)) if falhou else ""))


if __name__ == "__main__":
    main()

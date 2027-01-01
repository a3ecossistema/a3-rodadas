#!/usr/bin/env python3
"""A pagina do que espera ele: so o que depende de decisao ou ato dele.

Cada item sai de um registro do repositorio. Item resolvido desaparece na rodada
seguinte, porque a pagina e refeita do zero. Item repetido vira um item com
contagem, nunca uma lista sem fim.
"""
import datetime as dt
import json
import re

FUSO = dt.timezone(dt.timedelta(hours=-3))
SAIDA_HTML = "app/espera.html"
SAIDA_JSON = "app/espera.json"
BASE = "https://a3ecossistema.github.io/a3-rodadas/"


def agora():
    return dt.datetime.now(dt.timezone.utc)


def ler(caminho, padrao):
    try:
        with open(caminho, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return padrao


def quando(iso):
    if not iso:
        return "hora não registrada"
    try:
        return dt.datetime.fromisoformat(iso.replace("Z", "+00:00")).astimezone(FUSO).strftime("%d/%m %H:%M")
    except Exception:
        return "hora não registrada"


def mais_antigo(lista):
    validos = sorted([x for x in lista if x])
    return validos[0] if validos else None


def item(chave, o_que, porque, quando_fizer, link, rotulo_link, detectado_em, contagem=None, nao_medido=None):
    return {
        "id": chave,
        "o_que": o_que,
        "porque_depende": porque,
        "quando_fizer": quando_fizer,
        "link": link,
        "rotulo_link": rotulo_link,
        "detectado_em": detectado_em,
        "contagem": contagem,
        "nao_medido": nao_medido,
    }


def main():
    propostas = ler("app/propostas.json", {"propostas": []}).get("propostas", [])
    vendas = ler("app/vendas.json", {}).get("por_peca", {}) or {}
    videos = ler("app/video/videos.json", {"videos": []}).get("videos", [])
    fila = ler("app/fila.json", {"pedidos": []}).get("pedidos", [])
    celulas = ler("app/cidades/celulas.json", {"celulas": []})
    push = ler("app/push/inscricoes.json", {"inscricoes": []})

    itens = []

    # pedido de teste não é trabalho para você: fica fora da lista
    def e_teste(p):
        texto = ((p.get("nome") or "") + " " + ((p.get("pedido") or {}).get("url") or "")).lower()
        return "teste" in texto

    de_teste = [p for p in propostas if e_teste(p)]

    # 1) propostas sem valor no registro
    sem_valor = [p for p in propostas
                 if not e_teste(p) and (vendas.get(p.get("id")) or {}).get("valor") is None]
    if sem_valor:
        itens.append(item(
            "propostas_sem_valor",
            "%d proposta%s sem valor no registro" % (len(sem_valor), "" if len(sem_valor) == 1 else "s"),
            "o valor é digitado por você; o sistema não sugere número nenhum",
            "a proposta passa a ter valor, e ele entra no fechamento do dia quando a issue de registro é enviada",
            BASE + "app/propostas.html", "abrir as propostas",
            mais_antigo([p.get("quando") for p in sem_valor]), contagem=len(sem_valor)))

    # 2) valor digitado que ainda nao virou issue
    itens.append(item(
        "valor_sem_issue",
        "Valor digitado que ainda não virou issue",
        "só o seu navegador sabe o que foi digitado; o repositório não vê o campo antes da issue",
        "ao enviar a issue de registro, o valor e o estado passam a contar no fechamento",
        BASE + "app/proposta.html", "abrir a proposta",
        agora().isoformat(), nao_medido="não medido: o valor fica no navegador até a issue ser enviada"))

    # 3) pedidos de formulario sem issue
    nomes_com_issue = {(p.get("campos") or {}).get("nome") for p in fila}
    sem_issue = [v for v in videos
                 if v.get("origem") == "formulario" and (v.get("entrada") or {}).get("nome") not in nomes_com_issue]
    if sem_issue:
        itens.append(item(
            "pedidos_sem_issue",
            "%d peça%s sem pedido registrado (sem issue)" % (len(sem_issue), "" if len(sem_issue) == 1 else "s"),
            "a proposta e a corrente automática só andam com issue; sem ela a peça fica sem proposta. "
            "A maior parte é peça de demonstração, que não pede ato nenhum: confira pelo nome antes de agir",
            "com a issue aberta, a corrente monta a proposta na rodada seguinte",
            BASE + "app/fila-propostas.html", "abrir a fila de propostas",
            mais_antigo([v.get("gerado_em") for v in sem_issue]), contagem=len(sem_issue)))

    # 3b) peça pronta esperando ser entregue: o ato de mandar é seu
    para_entregar_todas = [p for p in fila if p.get("estado") == "peca"]
    para_entregar = [p for p in para_entregar_todas
                     if not e_teste({"nome": (p.get("campos") or {}).get("nome"), "pedido": {"url": p.get("url")}})]
    de_teste_entrega = [p for p in para_entregar_todas if p not in para_entregar]
    if para_entregar_todas:
        if para_entregar and de_teste_entrega:
            titulo_entrega = ("%d peça%s de cliente e %d de teste esperando entrega"
                              % (len(para_entregar), "" if len(para_entregar) == 1 else "s", len(de_teste_entrega)))
        elif para_entregar:
            titulo_entrega = ("%d peça%s pronta%s esperando entrega"
                              % (len(para_entregar), "" if len(para_entregar) == 1 else "s",
                                 "" if len(para_entregar) == 1 else "s"))
        else:
            titulo_entrega = ("%d peça%s de teste esperando entrega (nenhuma de cliente)"
                              % (len(de_teste_entrega), "" if len(de_teste_entrega) == 1 else "s"))
        itens.append(item(
            "pecas_para_entregar",
            titulo_entrega,
            "peça pronta não é entrega: quem manda para o cliente é você",
            "ao mandar e fechar a issue, o pedido sai da fila ativa e este item desaparece",
            BASE + "app/fila.html", "abrir a fila com o botão de mandar",
            mais_antigo([(p.get("peca") or {}).get("gerado_em") for p in para_entregar_todas]),
            contagem=len(para_entregar_todas)))

    # 4) conta do blog fora do navegador
    pendentes_blog = [c for c in celulas.get("celulas", [])
                      if "não está na conta" in ((c.get("post") or {}).get("estado") or "")]
    if pendentes_blog:
        itens.append(item(
            "blog_conta",
            "%d célula%s com post pronto e blog fora da conta" % (
                len(pendentes_blog), "" if len(pendentes_blog) == 1 else "s"),
            "publicar no blog exige entrar com a conta que administra a3ecossistema.blogspot.com",
            "o post da célula vai para o blog e a célula fecha os quatro artefatos",
            "https://www.blogger.com/", "abrir o Blogger",
            mais_antigo([c.get("gerado_em") for c in pendentes_blog]), contagem=len(pendentes_blog)))

    # 5) inscricao de push do aparelho
    inscricoes = push.get("inscricoes") or []
    if not inscricoes:
        itens.append(item(
            "push_aparelho",
            "Aparelho sem inscrição de push",
            "a permissão de notificação só pode ser dada por uma pessoa, no aparelho",
            "o aparelho passa a receber aviso quando sai artefato novo",
            BASE + "app/push.html", "abrir a inscrição",
            push.get("gerado_em") or agora().isoformat(), contagem=1))

    # 6) canal publico de contato: sem ele o pedido nao tem para onde ir
    def canal_publicado():
        # le as paginas que o visitante ve e procura e-mail ou numero publicado
        for caminho in ("app/pedido.html", "app/pedidos.html", "app/peca.html",
                        "app/index.html", "app/como-funciona.html"):
            try:
                with open(caminho, encoding="utf-8") as f:
                    texto = f.read()
            except Exception:
                continue
            if re.search(r"mailto:[^\s\"'?]+@", texto) or re.search(r"wa\.me/[0-9]{8,}", texto):
                return True
        return False

    if not canal_publicado():
        itens.append(item(
            "canal_de_contato",
            "Nenhum canal público de contato no site",
            "nenhuma página publica e-mail nem WhatsApp: quem quer a peça só consegue abrir issue no GitHub "
            "ou copiar o pedido e mandar para quem já conhece",
            "com um canal publicado (e-mail, WhatsApp ou o GitHub assumido como único canal), o pedido passa a ter para onde ir",
            BASE + "app/pedido.html", "abrir o pedido",
            agora().isoformat(), contagem=1))

    # 7) manutencao parada: se o workflow de hora em hora parar, ninguem fica sabendo
    manut = ler("app/manutencao.json", {})
    lido = manut.get("gerado_em")
    atraso_min = None
    if lido:
        try:
            atraso_min = (agora() - dt.datetime.fromisoformat(lido.replace("Z", "+00:00"))).total_seconds() / 60.0
        except Exception:
            atraso_min = None
    if atraso_min is not None and atraso_min > 150:
        itens.append(item(
            "manutencao_parada",
            "Manutenção sem leitura nova há %d h" % int(atraso_min // 60),
            "o manutencao.yml confere as URLs públicas de hora em hora, no minuto 20; "
            "se ele para, a página de manutenção e o histórico de falhas congelam sem avisar",
            "na próxima rodada do manutencao.yml a leitura volta e este item desaparece",
            "https://github.com/a3ecossistema/a3-rodadas/actions/workflows/manutencao.yml",
            "abrir o workflow da manutenção",
            lido, contagem=1))

    gerado = agora()
    saida = {
        "gerado_em": gerado.isoformat(),
        "regra": "só entra aqui o que depende de decisão ou ato dele; item resolvido sai na rodada seguinte; item repetido vira um item com contagem",
        "total_itens": len(itens),
        "itens": itens,
    }
    with open(SAIDA_JSON, "w", encoding="utf-8") as f:
        json.dump(saida, f, ensure_ascii=False, indent=1)

    linhas = []
    for i in itens:
        contagem = (" <span class=conta>%d</span>" % i["contagem"]) if i.get("contagem") else ""
        nota = ("<div class=naoMedido>%s</div>" % esc(i["nao_medido"])) if i.get("nao_medido") else ""
        linhas.append(
            "<tr><td><b>%s</b>%s</td><td>%s</td><td>%s</td><td><a href=\"%s\" target=\"_blank\" rel=\"noopener\">%s</a></td><td class=hora>%s</td></tr>"
            % (esc(i["o_que"]), contagem, esc(i["porque_depende"]), esc(i["quando_fizer"]),
               esc(i["link"]), esc(i["rotulo_link"]), esc(quando(i["detectado_em"]))))

    if not linhas:
        corpo = "<tr><td colspan=5 class=fraco>nada esperando você nesta rodada</td></tr>"
    else:
        corpo = "".join(linhas)

    html = """<!doctype html><html lang=pt-BR><meta charset=utf-8>
<meta name=viewport content="width=device-width,initial-scale=1">
<meta name="a3-gerado" content="%s">
<title>O que espera você · A3</title>
<style>body{margin:0;background:#faf8f4;color:#16181c;font:16px/1.55 system-ui,sans-serif}
.wrap{max-width:66rem;margin:0 auto;padding:28px 20px 60px}h1{font-size:24px;margin:0 0 6px}
p{color:#5d6470;font-size:14px}table{width:100%%;border-collapse:collapse;font-size:14px;background:#fff;margin-top:14px}
th{text-align:left;font-size:11px;text-transform:uppercase;letter-spacing:.07em;color:#5d6470;padding:9px 10px;border-bottom:1px solid #e3ded4}
td{padding:11px 10px;border-bottom:1px solid #f0ece4;vertical-align:top}
td.hora{white-space:nowrap;color:#5d6470;font-size:13px}.fraco{color:#8a9099}
.conta{display:inline-block;margin-left:6px;background:#14532d;color:#fff;border-radius:10px;padding:0 7px;font-size:12px}
.naoMedido{font-size:12px;color:#8a6d1f;margin-top:4px}
a{color:#14532d;text-decoration:none}footer{margin-top:24px;font-size:12px;color:#5d6470}
.relogio{margin:14px 0 0;padding:10px 12px;border-radius:10px;font-size:13px;background:#eef3ec;border-left:3px solid #14532d;color:#25412c}
.relogio.alerta{background:#fdecea;border-left-color:#b3261e;color:#5c1a15;font-weight:600}</style>
<div class=wrap><h1>O que espera você</h1>
<div id=relogio class=relogio>conferindo a hora da última rodada…</div>
<p>%d %s nesta rodada%s. Só entra aqui o que depende de decisão ou de um ato seu: o que o sistema faz sozinho fica fora. Item resolvido desaparece na rodada seguinte. Cada linha traz a hora em que o item foi detectado no registro.</p>
<table><thead><tr><th>O que</th><th>Por que depende de você</th><th>O que acontece quando você faz</th><th>Onde fazer</th><th>Detectado em</th></tr></thead>
<tbody>%s</tbody></table>
<footer>Fonte: app/propostas.json, app/vendas.json, app/video/videos.json, app/fila.json, app/cidades/celulas.json e app/push/inscricoes.json. Registro bruto: <a href="espera.json">espera.json</a> · <a href="fechamento.html">fechamento do dia</a> · <a href="estado.html">oito etapas</a></footer>
</div>
<script>
// se a rodada parar, esta pagina para de ser regerada: a idade do arquivo e o alarme
(function () {
  var meta = document.querySelector('meta[name="a3-gerado"]');
  var alvo = document.getElementById('relogio');
  if (!meta || !alvo) return;
  var t = Date.parse(meta.content);
  if (!t) { alvo.textContent = 'não consegui ler a hora desta rodada'; return; }
  var horas = (Date.now() - t) / 3600000;
  var num = function (v) { return String(v).replace('.', ','); };
  if (horas >= 3) {
    alvo.className = 'relogio alerta';
    alvo.textContent = 'Este painel foi gerado há ' + num(horas.toFixed(1)) + ' h. O relógio do site roda de hora em hora: passando de 3 h, a rodada parou e os itens abaixo podem estar velhos.';
  } else {
    alvo.className = 'relogio';
    alvo.textContent = 'Painel gerado há ' + Math.max(0, Math.round(horas * 60)) + ' min; o relógio roda de hora em hora.';
  }
})();
</script>
</html>""" % (agora().isoformat(), len(itens), "item" if len(itens) == 1 else "itens",
       (" (fora da conta: %d proposta%s de teste, que não é trabalho seu)" % (len(de_teste), "" if len(de_teste) == 1 else "s")) if de_teste else "",
       corpo)

    with open(SAIDA_HTML, "w", encoding="utf-8") as f:
        f.write(html)
    print("espera: %d itens (%s)" % (len(itens), ", ".join(i["id"] for i in itens)))


def esc(texto):
    return str(texto).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


if __name__ == "__main__":
    main()

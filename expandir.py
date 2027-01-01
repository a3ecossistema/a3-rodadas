#!/usr/bin/env python3
"""Duplica um ramo que ja existe para outra cidade, com o mesmo padrao.

Uso:
    python3 expandir.py --ramo vidraceiro --cidade Carapicuiba
    python3 expandir.py                # so refaz o indice e o registro

Cada celula (ramo x cidade) tem quatro artefatos:
  pagina   -> app/cidades/<ramo>-<cidade>.html, com canonical e texto proprio da cidade
  post     -> texto pronto em expandir/<ramo>-<cidade>.md, para publicar no blog
  sitemap  -> a pagina entra no sitemap porque publico.py varre app/cidades/
  peca     -> so existe quando ha um negocio real por tras; sem negocio, "não se aplica"

Regra do texto: nada de numero inventado sobre a cidade. Se nao houver dado
verificavel, o guia sai sem numero e sem promessa. Nada e publicado em rede
social e nada e enviado a ninguem.
"""
import argparse
import glob
import json
from urllib.parse import quote
import os
import re
import unicodedata
from datetime import datetime, timedelta, timezone

BASE = "https://a3ecossistema.github.io/a3-rodadas/"
DIR = "app/cidades"
REGISTRO = "app/cidades/celulas.json"
POSTS = "expandir"
FUSO = timezone(timedelta(hours=-3))

RAMOS = {
    "vidraceiro": {
        "nome": "Vidraceiro",
        "titulo": "Vidraceiro em {cidade}: o que perguntar antes de fechar o box",
        "abertura": "Antes de fechar o box do banheiro ou trocar um vidro, vale fazer as mesmas perguntas a qualquer vidraceiro de {cidade}. As respostas mudam de loja para loja, e é nelas que o orçamento se decide.",
        "perguntas": [
            ("Medida no local ou medida sua?",
             "Quem mede errado paga o vidro. Pergunte se a medida é feita no local e se o preço muda quando a parede está fora de esquadro."),
            ("Que tipo de vidro entra no box?",
             "Temperado é o comum em box. Pergunte a espessura e se o vidro vem com o furo e o recorte já feitos."),
            ("O prazo é por escrito?",
             "Pergunte a data de entrega e o que acontece se atrasar. Prazo falado é o que mais atrasa obra."),
            ("A instalação está no preço?",
             "Separar material e instalação muda o total. Pergunte se a equipe é da própria loja e se há taxa de deslocamento."),
            ("Como fica a garantia?",
             "Pergunte o prazo de garantia do vidro e da instalação, e o que ela cobre."),
            ("Vem nota fiscal?",
             "Nota fiscal é o que sustenta a garantia depois. Pergunte antes de pagar."),
        ],
        "fecho": "Com essas seis respostas você compara propostas olhando o mesmo conjunto, em vez de comparar só o número final.",
    },
    "eletricista": {
        "nome": "Eletricista",
        "titulo": "Eletricista em {cidade}: o que perguntar antes de autorizar o serviço",
        "abertura": "Antes de autorizar um serviço elétrico em {cidade}, vale fazer as mesmas perguntas a qualquer eletricista. As respostas mudam de profissional para profissional, e é nelas que o orçamento e a segurança se decidem.",
        "perguntas": [
            ("O orçamento é por ponto ou pelo serviço todo?",
             "Ponto é tomada, interruptor ou luminária. Pergunte como ele conta o ponto e o que entra na conta."),
            ("O material está no orçamento?",
             "Cabo, disjuntor e caixa mudam o total. Pergunte o que ele fornece e o que você compra."),
            ("O disjuntor e a fiação atuais aguentam?",
             "Pergunte se ele confere o quadro antes de ligar o circuito novo, e o que faz se não aguentar."),
            ("O serviço tem garantia por escrito?",
             "Pergunte o prazo de garantia do serviço e o que ela cobre."),
            ("Quem responde pelo teste no fim?",
             "Pergunte se ele testa o circuito com você presente e se volta se algo não funcionar."),
            ("Vem nota fiscal?",
             "Nota fiscal é o que sustenta a garantia depois. Pergunte antes de pagar."),
        ],
        "fecho": "Com essas seis respostas você compara orçamentos olhando o mesmo conjunto, em vez de comparar só o número final.",
    },
    "chaveiro": {
        "nome": "Chaveiro",
        "titulo": "Chaveiro em {cidade}: o que perguntar antes de deixar a chave",
        "abertura": "Trocar segredo, abrir porta ou copiar chave em {cidade} se resolve melhor com quatro perguntas feitas antes de entregar a chave a qualquer chaveiro.",
        "perguntas": [
            ("O segredo é trocado ou só copiado?",
             "Copiar chave não muda o segredo. Pergunte se a fechadura continua aceitando a chave antiga depois do serviço."),
            ("A chave fica com você durante o serviço?",
             "Pergunte onde a chave fica e se ela volta para a sua mão no fim."),
            ("O serviço tem garantia?",
             "Pergunte o que acontece se a chave nova não girar direito na sua porta."),
            ("Quanto custa a visita se não der para abrir?",
             "Pergunte o valor da visita antes de autorizar, e se ele muda em horário fora do comercial."),
            ("Vem nota fiscal?",
             "Nota fiscal é o que sustenta a garantia depois. Pergunte antes de pagar."),
        ],
        "fecho": "Com essas respostas você compara serviços iguais, em vez de comparar só o preço da chave.",
    },
    "pintor": {
        "nome": "Pintor",
        "titulo": "Pintor em {cidade}: o que perguntar antes de fechar o orçamento",
        "abertura": "Antes de fechar pintura em {cidade}, vale fazer as mesmas perguntas a qualquer pintor. A diferença entre dois orçamentos quase sempre está no que cada um inclui.",
        "perguntas": [
            ("A parede entra no orçamento?",
             "Massa corrida, lixa e selador mudam o resultado e o tempo. Pergunte o que está incluído antes da tinta."),
            ("A tinta está no preço?",
             "Pergunte se ele fornece a tinta, quantas demãos estão previstas e quem escolhe a marca."),
            ("O móvel é coberto ou removido?",
             "Pergunte como ele protege piso e móvel, e quem move o que precisa sair."),
            ("Quantos dias ele fica na casa?",
             "Pergunte a data de início e de término, e o que acontece se a parede precisar de mais demão."),
            ("O serviço tem garantia por escrito?",
             "Pergunte o prazo de garantia e o que ela cobre."),
            ("Vem nota fiscal?",
             "Nota fiscal é o que sustenta a garantia depois. Pergunte antes de pagar."),
        ],
        "fecho": "Com essas seis respostas você compara orçamentos pelo mesmo conjunto de trabalho, não só pelo número final.",
    },
    "barbearia": {
        "nome": "Barbearia",
        "titulo": "Barbearia em {cidade}: o que perguntar antes de sentar na cadeira",
        "abertura": "Antes de marcar horário em uma barbearia de {cidade}, vale fazer as mesmas perguntas a qualquer uma. As respostas mudam de casa para casa, e é nelas que o resultado e o preço se decidem.",
        "perguntas": [
            ("Precisa marcar hora ou atende por ordem de chegada?",
             "Pergunte se o horário marcado vale para o dia todo ou se existe fila. Isso muda quanto tempo você fica esperando."),
            ("O barbeiro é o mesmo do começo ao fim?",
             "Pergunte se quem começa o corte termina, e se o mesmo profissional atende na próxima vez."),
            ("O preço de corte e barba é separado?",
             "Pergunte o que está incluído no serviço e se sobrancelha, pezinho e acabamento entram no valor."),
            ("Como se paga?",
             "Pergunte se aceita cartão ou só dinheiro, e se pede sinal para horário marcado."),
            ("Vem nota fiscal?",
             "Nota fiscal é o que sustenta qualquer cobrança depois. Pergunte antes de pagar."),
        ],
        "fecho": "Com essas cinco respostas você compara barbearias olhando o mesmo conjunto de serviço, em vez de comparar só o preço do corte.",
    },
    "oficina": {
        "nome": "Oficina mecânica",
        "titulo": "Oficina em {cidade}: o que combinar antes de deixar o carro",
        "abertura": "Deixar o carro em uma oficina de {cidade} começa bem antes do orçamento. As perguntas abaixo definem quem responde pelo serviço e quanto ele pode custar, e valem para qualquer oficina da cidade.",
        "perguntas": [
            ("O orçamento é por escrito e antes do serviço?",
             "Peça o orçamento com as peças e a mão de obra separadas. Sem isso, o valor final fica aberto."),
            ("As peças são novas ou de reposição?",
             "Pergunte a marca da peça e se ela tem garantia própria. Peça de reposição muda o preço e o prazo."),
            ("Qual a garantia do serviço?",
             "Pergunte por quanto tempo e o que cobre: só a peça, só a mão de obra, ou as duas."),
            ("O carro fica no pátio da oficina ou em outro lugar?",
             "Pergunte onde o carro passa a noite e se o local é fechado."),
            ("Como se paga e quando?",
             "Pergunte se aceita cartão, se cobra sinal e se o pagamento é na entrega do carro."),
        ],
        "fecho": "Com essas respostas você compara oficinas pelo mesmo conjunto: orçamento por escrito, origem da peça, garantia, onde o carro fica e forma de pagamento.",
    },
    "sacolao": {
        "nome": "Sacolão",
        "titulo": "Sacolão em {cidade}: como comparar preço sem sair no prejuízo",
        "abertura": "Em um sacolão de {cidade} o preço da mesma fruta muda de semana para semana, e a comparação justa depende de três coisas: unidade, qualidade aparente e o que está na promoção do dia. As perguntas abaixo servem para qualquer sacolão.",
        "perguntas": [
            ("O preço é por quilo ou por caixa fechada?",
             "Pergunte a unidade antes de escolher. Caixa fechada costuma parecer mais barata e render menos."),
            ("A promoção vale para a quantidade que você leva ou só acima de um mínimo?",
             "Pergunte o mínimo da promoção. Sem isso, o preço anunciado não é o preço que você paga."),
            ("Dá para escolher peça por peça?",
             "Pergunte se pode montar a própria caixa ou se o freguês leva a que está separada."),
            ("Como se paga?",
             "Pergunte se aceita cartão e se há desconto para pagamento em dinheiro ou Pix."),
            ("Vem nota ou cupom?",
             "Cupom é o que permite conferir a pesagem depois. Pergunte antes de pagar."),
        ],
        "fecho": "Com essas cinco respostas você compara sacolões pela mesma régua: unidade de venda, regra da promoção, escolha da peça, forma de pagamento e comprovante.",
    },
    "papelaria": {
        "nome": "Papelaria",
        "titulo": "Papelaria em {cidade}: o que confirmar antes de mandar imprimir",
        "abertura": "Em uma papelaria de {cidade} o mesmo pedido pode sair por preços bem diferentes conforme o papel, a quantidade e o prazo. As perguntas abaixo servem para qualquer balcão da cidade e evitam retrabalho depois de pagar.",
        "perguntas": [
            ("O preço é por folha, por pacote ou por tiragem?",
             "Pergunte a unidade de cobrança antes de pedir orçamento. Cem folhas soltas e cem cópias encadernadas não são a mesma coisa."),
            ("Tem quantidade mínima?",
             "Pergunte o mínimo para cópia, impressão colorida e encadernação. Abaixo do mínimo o preço por unidade muda."),
            ("Qual arquivo vocês aceitam?",
             "Pergunte o formato e se conferem o arquivo antes de imprimir. Arquivo em PDF fecha a dúvida de fonte e margem."),
            ("Qual o prazo, e o serviço é na hora?",
             "Pergunte o prazo por escrito quando o pedido é grande. Trabalho na hora costuma ter limite de quantidade."),
            ("Vem nota e como se paga?",
             "Pergunte se emitem nota e se aceitam cartão. Nota é o que sustenta troca de material impresso errado."),
        ],
        "fecho": "Com essas cinco respostas você compara papelarias pela mesma régua: unidade de cobrança, mínimo, formato aceito, prazo e comprovante.",
    },
    "petshop": {
        "nome": "Petshop",
        "titulo": "Petshop em {cidade}: o que perguntar antes de deixar o animal",
        "abertura": "Banho, tosa e hospedagem em um petshop de {cidade} dependem de detalhes que quase ninguém pergunta no balcão. As perguntas abaixo valem para qualquer petshop e mudam o resultado do serviço.",
        "perguntas": [
            ("Quem cuida do animal e essa pessoa fica o tempo todo?",
             "Pergunte quem faz o banho e a tosa e se o animal fica sozinho em algum momento do dia."),
            ("O preço é por porte ou por raça?",
             "Pergunte a régua usada para cobrar e o que está incluído: secagem, perfume, corte de unha, ouvido."),
            ("O animal fica preso em gaiola enquanto espera?",
             "Pergunte onde o animal espera a vez e por quanto tempo. Isso muda o estresse do bicho."),
            ("Exigem vacina em dia?",
             "Pergunte quais vacinas pedem e se conferem a carteira na entrada."),
            ("Como se paga e vem nota?",
             "Pergunte se aceita cartão, se cobra sinal por horário marcado e se emite nota."),
        ],
        "fecho": "Com essas cinco respostas você compara petshops pelo que importa para o animal: quem cuida, como cobram, onde ele espera, exigência sanitária e comprovante.",
    },
    "padaria": {
        "nome": "Padaria",
        "titulo": "Padaria em {cidade}: o que perguntar antes de encomendar",
        "abertura": "Encomenda em padaria de {cidade} se resolve com quatro perguntas feitas antes, na hora de fechar o pedido.",
        "perguntas": [
            ("Qual o prazo para encomenda grande?",
             "Pergunte quantos dias antes a encomenda precisa ser fechada, e se o dia da entrega muda o prazo."),
            ("O que esta incluido no preço?",
             "Pergunte se embalagem, transporte e montagem entram no valor."),
            ("Como se paga?",
             "Pergunte se pede sinal, quanto, e se o sinal volta em caso de desistência."),
            ("Vem nota fiscal?",
             "Pergunte antes de pagar: a nota sustenta qualquer cobrança depois."),
        ],
        "fecho": "Quatro respostas e você compara encomendas pelo mesmo conjunto, não só pelo preço.",
    },
}


def sem_acento(t):
    s = "".join(c for c in unicodedata.normalize("NFD", str(t or "")) if unicodedata.category(c) != "Mn")
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


def agora():
    return datetime.now(timezone.utc)


def esc(t):
    return (str(t or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
            .replace('"', "&quot;"))


def ler_registro():
    try:
        with open(REGISTRO, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {"gerado_em": None, "regra": REGRA, "celulas": []}


REGRA = ("cada celula e um ramo numa cidade; a página sai do gerador com texto próprio da cidade "
         "e sem número inventado; o post e gerado como texto e so conta quando tem URL publica; "
         "a peca so existe com negocio real")


def slug_peca(texto):
    """Mesma regra do promo/build.mjs, para o id da peça bater com o registro."""
    t = re.sub(r"[^a-z0-9]+", "-", sem_acento(texto).lower()).strip("-")
    return (t[:48] or "promo")


def peca_do_guia(ramo_id, cidade):
    """Devolve (video, cartaz) da peça de guia da célula, quando já renderizada."""
    if ramo_id not in RAMOS:
        return None
    ident = "promo-" + slug_peca("Guia A3 · %s em %s" % (RAMOS[ramo_id]["nome"], cidade))
    try:
        with open("app/video/videos.json", encoding="utf-8") as f:
            videos = json.load(f).get("videos", [])
    except Exception:
        return None
    for v in videos:
        if v.get("id") == ident and v.get("formato") == "vertical" and v.get("tipo") == "guia-12s":
            return v.get("arquivo"), v.get("poster")
    return None


def bloco_pedido(ramo_id, cidade):
    """Caminho para o formulário de pedido, já com ramo e cidade desta célula.

    O botão é só caminho: não promete preço, prazo nem resultado.
    """
    nome = RAMOS.get(ramo_id, {}).get("nome") or ramo_id
    url = "../pedido.html?ramo=%s&cidade=%s" % (ramo_id, quote(cidade))
    return ('<div class=pedido><a href="%s">Pedir uma peça de %s em %s</a>'
            '<span>O formulário abre com o ramo e a cidade desta página. O resto você preenche.</span></div>'
            % (esc(url), esc(nome.lower()), esc(cidade)))


def bloco_peca(ramo_id, cidade):
    """Bloco de link para a peça de guia da célula; vazio enquanto não existir."""
    achado = peca_do_guia(ramo_id, cidade)
    if not achado or not achado[0]:
        return ""
    video, cartaz = achado
    cartaz_html = (' · <a href="%s">cartaz</a>' % esc(cartaz)) if cartaz else ""
    return ('<div class=peca><b>Peça de guia desta célula</b>'
            '<span>Vídeo curto montado com a primeira pergunta do guia. É peça do guia do A3, '
            'não de um negócio: não há empresa, preço nem contato de cliente aqui.</span>'
            '<a href="%s">abrir o vídeo</a>%s</div>' % (esc(video), cartaz_html))


def pagina(ramo_id, cidade):
    r = RAMOS[ramo_id]
    cidade_esc = esc(cidade)
    url = BASE + "%s/%s-%s.html" % (DIR, ramo_id, sem_acento(cidade))
    titulo = r["titulo"].format(cidade=cidade)
    itens = "".join(
        "<li><b>%s</b><span>%s</span></li>" % (esc(p), esc(resp)) for p, resp in r["perguntas"])
    return """<!doctype html>
<html lang=pt-BR>
<head>
<meta charset=utf-8>
<meta name=viewport content="width=device-width,initial-scale=1">
<title>%s</title>
<meta name="description" content="%s">
<link rel="canonical" href="%s">
<meta property="og:type" content="article">
<meta property="og:site_name" content="A3">
<meta property="og:title" content="%s">
<meta property="og:description" content="Guia de perguntas para contratar %s em %s, sem número inventado sobre a cidade.">
<meta property="og:url" content="%s">
<style>
:root{color-scheme:light}
*{box-sizing:border-box}
body{margin:0;background:#faf8f4;color:#16181c;font:16px/1.6 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif}
.wrap{max-width:44rem;margin:0 auto;padding:30px 20px 70px}
.marca{font-size:11px;letter-spacing:.18em;text-transform:uppercase;color:#5d6470}
h1{font-size:26px;line-height:1.25;margin:8px 0 12px}
p.lead{font-size:17px;color:#3b414c;margin:0 0 18px}
ul{list-style:none;padding:0;margin:0;display:grid;gap:10px}
li{background:#fff;border:1px solid #e3ded4;border-radius:12px;padding:12px 14px}
li b{display:block;font-size:15px;margin-bottom:3px}
li span{font-size:14px;color:#4a5260}
.fecho{margin-top:16px;font-size:15px}
.aviso{margin-top:22px;background:#fdf6e7;border:1px solid #efe0bd;border-radius:10px;padding:10px 12px;font-size:13px;color:#5a4a20}
.peca{margin-top:18px;background:#eef4ec;border:1px solid #cfe0cb;border-radius:12px;padding:12px 14px;font-size:14px}
.peca b{display:block;font-size:14px;margin-bottom:3px}
.peca span{display:block;color:#3b414c;margin-bottom:6px}
.peca a{color:#14532d}
.pedido{margin-top:16px;background:#fff;border:1px solid #e3ded4;border-radius:12px;padding:12px 14px}
.pedido a{display:inline-block;background:#14532d;color:#fff;text-decoration:none;font-weight:600;padding:10px 14px;border-radius:10px}
.pedido span{display:block;margin-top:6px;font-size:13px;color:#5d6470}
footer{margin-top:24px;font-size:12px;color:#5d6470;line-height:1.6}
footer a{color:#14532d}
</style>
</head>
<body>
<div class=wrap>
<div class=marca>A3 · %s em %s</div>
<h1>%s</h1>
<p class=lead>%s</p>
<ul>%s</ul>
<p class=fecho>%s</p>
%s%s<div class=aviso>Este guia não traz dado sobre a cidade: não há número de mercado, crescimento ou pesquisa local aqui. São perguntas que valem em qualquer cidade, com o nome da sua.</div>
<footer>
Fonte: guia do próprio A3, gerado a partir do ramo %s. Página gerada em %s.
<a href="../como-funciona.html">como funciona</a> · <a href="../segmentos/">peças por ramo</a> · <a href="../pedido.html">pedir uma peça</a>
</footer>
</div>
</body>
</html>
""" % (esc(titulo), esc(r["abertura"].format(cidade=cidade)), url, esc(titulo),
       esc(r["nome"].lower()), cidade_esc, url, esc(r["nome"]), cidade_esc, esc(titulo),
       esc(r["abertura"].format(cidade=cidade)), itens, esc(r["fecho"]),
       bloco_peca(ramo_id, cidade), bloco_pedido(ramo_id, cidade),
       esc(ramo_id), agora().astimezone(FUSO).strftime("%d/%m/%Y %H:%M"))


def texto_do_post(ramo_id, cidade):
    r = RAMOS[ramo_id]
    linhas = [r["titulo"].format(cidade=cidade), ""]
    linhas.append(r["abertura"].format(cidade=cidade))
    linhas.append("")
    for p, resp in r["perguntas"]:
        linhas.append("**%s**" % p)
        linhas.append(resp)
        linhas.append("")
    linhas.append(r["fecho"])
    linhas.append("")
    linhas.append("Este texto não traz número sobre a cidade: são perguntas que valem em qualquer lugar.")
    return "\n".join(linhas)


def gera(ramo_id, cidade, publicar_post=False):
    if ramo_id not in RAMOS:
        raise SystemExit("ramo desconhecido: %s (tenho: %s)" % (ramo_id, ", ".join(RAMOS)))
    os.makedirs(DIR, exist_ok=True)
    os.makedirs(POSTS, exist_ok=True)
    arquivo = os.path.join(DIR, "%s-%s.html" % (ramo_id, sem_acento(cidade)))
    with open(arquivo, "w", encoding="utf-8") as f:
        f.write(pagina(ramo_id, cidade))
    caminho_post = os.path.join(POSTS, "%s-%s.md" % (ramo_id, sem_acento(cidade)))
    with open(caminho_post, "w", encoding="utf-8") as f:
        f.write(texto_do_post(ramo_id, cidade) + "\n")

    dados = ler_registro()
    url = BASE + arquivo.replace("app/", "app/", 1)
    celulas = [c for c in dados.get("celulas", [])
               if not (c.get("ramo") == ramo_id and sem_acento(c.get("cidade")) == sem_acento(cidade))]
    celulas.append({
        "ramo": ramo_id,
        "cidade": cidade,
        "gerado_em": agora().isoformat().replace("+00:00", "Z"),
        "página": {"url": url, "arquivo": arquivo, "estado": "gerada"},
        "post": {"url": None, "arquivo": caminho_post, "estado": "texto pronto, sem URL publica"},
        "sitemap": {"estado": "entra na proxima rodada (público.py varre app/cidades/)"},
        "peca": {"estado": "não se aplica sem negocio real"},
    })
    dados["celulas"] = sorted(celulas, key=lambda c: (c["ramo"], sem_acento(c["cidade"])))
    dados["gerado_em"] = agora().isoformat().replace("+00:00", "Z")
    dados["regra"] = REGRA
    with open(REGISTRO, "w", encoding="utf-8") as f:
        json.dump(dados, f, ensure_ascii=False, indent=1)
    return url, caminho_post


def indice():
    """Reescreve app/cidades/index.html com o que existe de verdade no disco."""
    dados = ler_registro()
    celulas = dados.get("celulas", [])
    linhas = []
    for c in celulas:
        completa = bool(c.get("post", {}).get("url")) and bool(c.get("página", {}).get("url"))
        linhas.append("<tr><td>%s</td><td>%s</td><td><a href='%s'>página</a></td><td>%s</td><td>%s</td></tr>" % (
            esc(c["ramo"]), esc(c["cidade"]),
            esc(c.get("página", {}).get("url") or "#"),
            ("<a href='%s'>post</a>" % esc(c["post"]["url"])) if c.get("post", {}).get("url")
            else esc(c.get("post", {}).get("estado") or "—"),
            "completa" if completa else "incompleta"))
    os.makedirs(DIR, exist_ok=True)
    with open(os.path.join(DIR, "index.html"), "w", encoding="utf-8") as f:
        f.write("""<!doctype html><html lang=pt-BR><meta charset=utf-8>
<meta name=viewport content="width=device-width,initial-scale=1">
<title>Células por ramo e cidade · A3</title>
<link rel="canonical" href="%sapp/cidades/index.html">
<style>body{margin:0;background:#faf8f4;color:#16181c;font:16px/1.55 system-ui,sans-serif}
.wrap{max-width:56rem;margin:0 auto;padding:28px 20px 60px}h1{font-size:24px;margin:0 0 6px}
p{color:#5d6470;font-size:14px}table{width:100%%;border-collapse:collapse;font-size:14px;background:#fff}
th{text-align:left;font-size:11px;text-transform:uppercase;letter-spacing:.07em;color:#5d6470;padding:9px 10px;border-bottom:1px solid #e3ded4}
td{padding:10px;border-bottom:1px solid #f0ece4}td a{color:#14532d;text-decoration:none}
footer{margin-top:20px;font-size:12px;color:#5d6470}
p.pedido{background:#eef4ec;border:1px solid #cfe0cb;border-radius:12px;padding:12px 14px;color:#2c3a2a}
p.pedido a{color:#14532d;font-weight:600}</style>
<div class=wrap><h1>Células: ramo × cidade</h1>
<p>Cada célula tem quatro artefatos: página, post, sitemap e peça. A peça só existe quando há negócio real por trás.</p>
<p class=pedido>Quer a peça do seu próprio negócio, com o nome, a cidade e a sua frase? O pedido é um formulário de seis campos: <a href="../pedido.html">pedir uma peça</a> · <a href="../como-funciona.html">como funciona</a></p>
<table><thead><tr><th>Ramo</th><th>Cidade</th><th>Página</th><th>Post</th><th>Célula</th></tr></thead>
<tbody>%s</tbody></table>
<footer>Registro bruto: <a href="celulas.json">celulas.json</a> · <a href="../estado.html">oito etapas</a></footer>
</div></html>""" % (BASE, "".join(linhas) or "<tr><td colspan=5>nenhuma célula ainda</td></tr>"))


# Celulas que precisam existir em todo ciclo. O gerador garante a pagina e o
# registro; o post entra sozinho quando o slug aparece em blog-posts.json.
CELULAS_FIXAS = [("barbearia", "Osasco"), ("oficina", "Osasco"), ("sacolao", "Osasco"),
                 ("papelaria", "Osasco"), ("petshop", "Osasco"),
                 ("padaria", "Carapicuíba"), ("barbearia", "Carapicuíba"),
                 ("oficina", "Carapicuíba"), ("sacolao", "Carapicuíba"), ("papelaria", "Carapicuíba"), ("petshop", "Carapicuíba")]


def registrar(ramo_id, cidade):
    """Garante a celula no registro, com o post publicado quando existir."""
    dados = ler_registro()
    slug = "%s-%s" % (ramo_id, sem_acento(cidade))
    arquivo = os.path.join(DIR, "%s.html" % slug)
    post_url = None
    post_arq = os.path.join(POSTS, "%s.md" % slug)
    try:
        with open("app/blog-posts.json", encoding="utf-8") as f:
            bruto = json.load(f)
        lista = bruto.get("posts", bruto) if isinstance(bruto, dict) else bruto
        for item in lista:
            if item.get("slug") == slug and item.get("url"):
                post_url = item["url"]
                break
    except Exception:
        pass
    celulas = [c for c in dados.get("celulas", [])
               if not (c.get("ramo") == ramo_id and sem_acento(c.get("cidade")) == sem_acento(cidade))]
    celulas.append({
        "ramo": ramo_id,
        "cidade": cidade,
        "gerado_em": agora().isoformat().replace("+00:00", "Z"),
        "página": {"url": BASE + arquivo, "arquivo": arquivo, "estado": "gerada"},
        "post": {"url": post_url, "arquivo": post_arq,
                 "estado": "publicado no site" if post_url else "texto pronto, sem URL publica"},
        "sitemap": {"estado": "entra na proxima rodada (público.py varre app/cidades/)"},
        "peca": {"estado": "não se aplica sem negocio real"},
    })
    dados["celulas"] = sorted(celulas, key=lambda c: (c["ramo"], sem_acento(c["cidade"])))
    dados["gerado_em"] = agora().isoformat().replace("+00:00", "Z")
    dados["regra"] = REGRA
    with open(REGISTRO, "w", encoding="utf-8") as f:
        json.dump(dados, f, ensure_ascii=False, indent=1)
    return post_url


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--ramo")
    p.add_argument("--cidade")
    a = p.parse_args()
    if a.ramo and a.cidade:
        url, post = gera(a.ramo, a.cidade)
        print("página: %s" % url)
        print("post (texto): %s" % post)
    # toda celula registrada tem a pagina reescrita pelo gerador atual,
    # senao pagina antiga fica sem o que o gerador passou a saber mostrar
    registro = ler_registro().get("celulas", [])
    for c in registro:
        ramo_id, cidade = c.get("ramo"), c.get("cidade")
        if ramo_id not in RAMOS or not cidade:
            continue
        arquivo = os.path.join(DIR, "%s-%s.html" % (ramo_id, sem_acento(cidade)))
        with open(arquivo, "w", encoding="utf-8") as f:
            f.write(pagina(ramo_id, cidade))

    for ramo_id, cidade in CELULAS_FIXAS:
        if ramo_id not in RAMOS:
            continue
        arquivo = os.path.join(DIR, "%s-%s.html" % (ramo_id, sem_acento(cidade)))
        with open(arquivo, "w", encoding="utf-8") as f:
            f.write(pagina(ramo_id, cidade))
        caminho_post = os.path.join(POSTS, "%s-%s.md" % (ramo_id, sem_acento(cidade)))
        os.makedirs(POSTS, exist_ok=True)
        if not os.path.exists(caminho_post):
            with open(caminho_post, "w", encoding="utf-8") as f:
                f.write(texto_do_post(ramo_id, cidade) + "\n")
        post_url = registrar(ramo_id, cidade)
        print("celula garantida: %s/%s (post: %s)" % (ramo_id, cidade, "sim" if post_url else "nao"))
    indice()
    dados = ler_registro()
    print("celulas: %d" % len(dados.get("celulas", [])))


if __name__ == "__main__":
    main()

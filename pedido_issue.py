#!/usr/bin/env python3
"""Le o pedido que chegou como issue e decide se ele pode rodar sozinho.

Regra (o repositorio e publico): so o pedido aberto pelo dono do repositorio
gera peca automaticamente. Pedido de qualquer outra pessoa nao roda: fica na
fila como aguardando aprovacao. Pedido sem os campos obrigatorios tambem nao
roda, e a fila mostra o que faltou.

Escreve em $GITHUB_OUTPUT: autorizado, motivo, nome, servico, cidade, fala,
contato, foto_url, logo_url, autor, numero.
Nao renderiza nada, nao chama a rede e nao publica: so decide.
"""
import json
import os
import re
import sys
import unicodedata

CAMPOS = [
    ("Negócio", "nome"),
    ("Serviço", "servico"),
    ("Cidade", "cidade"),
    ("Frase falada", "fala"),
    ("Contato", "contato"),
    ("Foto de fundo", "foto_url"),
    ("Logo", "logo_url"),
]
OBRIGATORIOS = ["nome", "servico", "cidade", "fala"]
VAZIOS = {"", "(falta)", "(sem contato)", "(sem foto, fundo gerado)", "(sem logo)", "—", "-"}


def norm(t):
    s = "".join(c for c in unicodedata.normalize("NFD", str(t or "")) if unicodedata.category(c) != "Mn")
    return re.sub(r"[^a-z0-9]+", " ", s.lower()).strip()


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


def url_de(valor):
    """Aceita so http(s); qualquer outra coisa vira vazio."""
    v = str(valor or "").strip()
    return v if re.match(r"^https?://", v, re.I) else ""


def saida(dados):
    caminho = os.environ.get("GITHUB_OUTPUT")
    linhas = ["%s=%s" % (k, str(v).replace("\n", " ")) for k, v in dados.items()]
    if caminho:
        with open(caminho, "a", encoding="utf-8") as f:
            f.write("\n".join(linhas) + "\n")
    for l in linhas:
        print(l)


def main():
    caminho = os.environ.get("GITHUB_EVENT_PATH")
    evento = {}
    if caminho and os.path.exists(caminho):
        try:
            evento = json.load(open(caminho, encoding="utf-8"))
        except Exception as e:
            print("nao consegui ler o evento: %s" % e, file=sys.stderr)

    if not evento.get("issue"):
        print("evento sem issue: nada a decidir")
        saida({"autorizado": "false", "motivo": "evento sem issue", "evento": os.environ.get("GITHUB_EVENT_NAME", "")})
        return

    issue = evento["issue"]
    repo = evento.get("repository") or {}
    dono = ((repo.get("owner") or {}).get("login") or "").strip()
    autor = ((issue.get("user") or {}).get("login") or "").strip()
    numero = issue.get("number")
    corpo = issue.get("body") or ""
    campos = campos_do_corpo(corpo)

    faltam = [c for c in OBRIGATORIOS if str(campos.get(c, "")).strip().lower() in VAZIOS]
    dados = {
        "autor": autor,
        "numero": numero or "",
        "nome": campos.get("nome", ""),
        "servico": campos.get("servico", ""),
        "cidade": campos.get("cidade", ""),
        "fala": campos.get("fala", ""),
        "contato": campos.get("contato", "") if campos.get("contato", "").strip().lower() not in VAZIOS else "",
        "foto_url": url_de(campos.get("foto_url", "")),
        "logo_url": url_de(campos.get("logo_url", "")),
    }

    if dono and autor and autor.lower() != dono.lower():
        dados["autorizado"] = "false"
        dados["motivo"] = "aberto por %s; pedido de terceiro aguarda aprovacao do dono" % autor
    elif faltam:
        dados["autorizado"] = "false"
        dados["motivo"] = "faltam campos: " + ", ".join(faltam)
    else:
        dados["autorizado"] = "true"
        dados["motivo"] = ""

    print("issue #%s de %s: autorizado=%s%s" % (numero, autor, dados["autorizado"],
          (" (" + dados["motivo"] + ")") if dados["motivo"] else ""))
    saida(dados)


if __name__ == "__main__":
    main()

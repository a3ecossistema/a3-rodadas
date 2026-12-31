#!/usr/bin/env python3
"""Avisa os buscadores a cada publicação, pelo IndexNow.

IndexNow é protocolo aberto: a chave fica publicada no site e o envio é um POST
com as URLs novas. Sem conta, sem token, sem serviço pago.

Regra de ouro: cada URL é enviada uma vez. O que já foi aceito fica guardado em
app/indexnow.json e não volta. Falha de envio não derruba a rodada: o código da
resposta fica registrado e o relógio segue.
"""
import json
import os
import re
import sys
import urllib.error
import urllib.request

SITEMAP = "sitemap.xml"
REGISTRO = "app/indexnow.json"
ENDPOINT = "https://api.indexnow.org/indexnow"
HOST = "a3ecossistema.github.io"
BASE = "https://a3ecossistema.github.io/a3-rodadas/"
LIMITE = 100
AGENTE = "a3-indexnow/1.0 (+https://a3ecossistema.github.io/a3-rodadas/)"


def chave():
    """A chave é o nome do arquivo de verificação na raiz do site."""
    for nome in sorted(os.listdir(".")):
        if re.fullmatch(r"[0-9a-f]{32}\.txt", nome):
            with open(nome, encoding="utf-8") as f:
                return f.read().strip(), nome
    return None, None


def urls_do_sitemap():
    try:
        with open(SITEMAP, encoding="utf-8") as f:
            xml = f.read()
    except Exception:
        return []
    return re.findall(r"<loc>\s*([^<\s]+)\s*</loc>", xml)


def ler_registro():
    try:
        with open(REGISTRO, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {"regra": "cada URL entra uma vez; o que foi aceito fica aqui",
                "endpoint": ENDPOINT, "enviados": {}, "ultimo_envio": None}


def main():
    k, arquivo = chave()
    if not k:
        print("indexnow: sem arquivo de chave na raiz; nada a enviar")
        return 0
    registro = ler_registro()
    enviados = registro.get("enviados", {})
    urls = list(dict.fromkeys(u for u in urls_do_sitemap() if u.startswith(BASE)))
    novas = [u for u in urls if u not in enviados]
    if not novas:
        print("indexnow: nada novo (sitemap com %d URLs, todas já enviadas)" % len(urls))
        registro["ultimo_envio"] = registro.get("ultimo_envio")
        registro["total_urls"] = len(urls)
        registro["pendentes"] = 0
        _gravar(registro)
        return 0

    lote = novas[:LIMITE]
    corpo = json.dumps({
        "host": HOST,
        "key": k,
        "keyLocation": BASE + arquivo,
        "urlList": lote,
    }).encode("utf-8")
    pedido = urllib.request.Request(ENDPOINT, data=corpo, method="POST",
                                    headers={"Content-Type": "application/json; charset=utf-8",
                                             "User-Agent": AGENTE})
    codigo = None
    motivo = None
    try:
        with urllib.request.urlopen(pedido, timeout=30) as r:
            codigo = r.getcode()
            r.read(200)
    except urllib.error.HTTPError as e:
        codigo = e.code
        try:
            motivo = e.read(200).decode("utf-8", "replace")[:200]
        except Exception:
            motivo = None
    except Exception as e:
        motivo = "%s: %s" % (type(e).__name__, str(e)[:120])

    aceito = codigo in (200, 202)
    if aceito:
        agora = __import__("datetime").datetime.now(__import__("datetime").timezone.utc)
        for u in lote:
            enviados[u] = {"em": agora.isoformat().replace("+00:00", "Z"), "codigo": codigo}
    registro["enviados"] = enviados
    registro["total_urls"] = len(urls)
    registro["pendentes"] = max(0, len(urls) - len(enviados))
    registro["ultimo_envio"] = {
        "em": __import__("datetime").datetime.now(__import__("datetime").timezone.utc)
              .isoformat().replace("+00:00", "Z"),
        "codigo": codigo,
        "enviadas": len(lote),
        "aceitas": len(lote) if aceito else 0,
        "motivo": motivo,
        "endpoint": ENDPOINT,
        "chave_em": BASE + arquivo,
    }
    _gravar(registro)
    print("indexnow: %d URL(s) enviadas, resposta %s%s"
          % (len(lote), codigo, (" — " + motivo[:80]) if motivo else ""))
    return 0


def _gravar(registro):
    os.makedirs(os.path.dirname(REGISTRO), exist_ok=True)
    with open(REGISTRO, "w", encoding="utf-8") as f:
        json.dump(registro, f, ensure_ascii=False, indent=1)


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""Pecas de guia: um video curto por celula (ramo x cidade), montado a partir
das perguntas do proprio guia.

Diferente da promo, aqui nao existe negocio por tras: a peca e do guia do A3,
marcada como peca de guia no registro e no proprio texto da tela.

Uso:
  python3 guia.py                  # escreve promo/guias.json com todas as celulas
  python3 guia.py --limite 4       # so as que ainda nao tem video, no maximo 4
  python3 guia.py --marcar         # depois do render: marca tipo guia-12s no videos.json
"""
import argparse
import importlib.util
import json
import os
import re
import unicodedata

REGISTRO_CELULAS = "app/cidades/celulas.json"
LOTE = "promo/guias.json"
VIDEOS = "app/video/videos.json"
VIDEO_DIR = "app/video"
TIPO = "guia-12s"


def sem_acento(texto):
    return "".join(c for c in unicodedata.normalize("NFD", str(texto))
                   if unicodedata.category(c) != "Mn")


def slug(texto):
    """Mesma regra do promo/build.mjs, para o id bater com o do render."""
    t = re.sub(r"[^a-z0-9]+", "-", sem_acento(texto).lower()).strip("-")
    return (t[:48] or "promo")


def ramos():
    spec = importlib.util.spec_from_file_location("expandir", "expandir.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.RAMOS


def celulas():
    try:
        with open(REGISTRO_CELULAS, encoding="utf-8") as f:
            return json.load(f).get("celulas", [])
    except Exception:
        return []


def entrada(ramo_id, cidade, ficha):
    pergunta, resposta = ficha["perguntas"][0]
    return {
        "nome": "Guia A3 · %s em %s" % (ficha["nome"], cidade),
        "servico": pergunta,
        "cidade": cidade,
        "imagem": None,
        "logo": None,
        "fala": resposta,
        "contato": None,
        "peca": "guia",
        "ramo": ramo_id,
    }


def id_da(entrada):
    return "promo-" + slug(entrada["nome"])


def montar(limite=None):
    fichas = ramos()
    feitas = 0
    lote = []
    for c in celulas():
        ramo_id, cidade = c.get("ramo"), c.get("cidade")
        ficha = fichas.get(ramo_id)
        if not ficha:
            continue
        e = entrada(ramo_id, cidade, ficha)
        if limite:
            if os.path.exists(os.path.join(VIDEO_DIR, id_da(e) + ".mp4")):
                continue
            if feitas >= limite:
                break
            feitas += 1
        lote.append(e)
    os.makedirs(os.path.dirname(LOTE) or ".", exist_ok=True)
    with open(LOTE, "w", encoding="utf-8") as f:
        json.dump(lote, f, ensure_ascii=False, indent=1)
    return lote


def marcar():
    try:
        with open(VIDEOS, encoding="utf-8") as f:
            dados = json.load(f)
    except Exception:
        return 0
    marcadas = 0
    for v in dados.get("videos", []):
        if str(v.get("id", "")).startswith("promo-guia-a3"):
            if v.get("tipo") != TIPO:
                v["tipo"] = TIPO
                marcadas += 1
            v["peca"] = "guia"
            v["sem_negocio"] = True
    with open(VIDEOS, "w", encoding="utf-8") as f:
        json.dump(dados, f, ensure_ascii=False, indent=1)
    return marcadas


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--limite", type=int, default=None)
    p.add_argument("--marcar", action="store_true")
    a = p.parse_args()
    if a.marcar:
        print("marcadas como %s: %d" % (TIPO, marcar()))
        return
    lote = montar(a.limite)
    print("lote de guias: %d peca(s) em %s" % (len(lote), LOTE))
    for e in lote[:5]:
        print("  %s | %s" % (id_da(e), e["servico"][:60]))


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Fecha a corrente do pedido sem ninguem no meio.

O que faz, nesta ordem:
 1) le as issues do repositorio (mesma leitura da fila);
 2) todo pedido do dono, com os campos obrigatorios e ainda sem peca, entra na
    producao automaticamente (limite de pecas por rodada para nao estourar o run);
 3) todo pedido que ja tem peca ganha registro de proposta em app/propostas.json,
    com estado "gerada" e a hora em que a proposta foi gerada;
 4) pedido que nao pode ser produzido nao trava a fila: fica com estado de
    pendencia e o motivo em uma linha.

Nao envia nada a ninguem, nao preenche preco, nao publica em rede social e nao
gasta: so produz o que ja foi pedido e registra a proposta.
"""
import json
import os
import subprocess
from datetime import datetime, timezone

import fila

SAIDA = "app/propostas.json"
LIMITE_POR_RODADA = 1


def agora():
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def registro_anterior():
    try:
        with open(SAIDA, encoding="utf-8") as f:
            dados = json.load(f)
        return {p["id"]: p for p in dados.get("propostas", [])}
    except Exception:
        return {}


def acha_peca(pecas, campos, titulo):
    alvo = fila.norm(campos.get("nome") or titulo or "")
    for v in pecas:
        e = v.get("entrada") or {}
        if fila.norm(e.get("nome")) and fila.norm(e.get("nome")) == alvo:
            return v
    for v in pecas:
        e = v.get("entrada") or {}
        if fila.norm(e.get("nome")) and fila.norm(e.get("nome")) in fila.norm(titulo or ""):
            return v
    return None


def produz(campos):
    """Monta a peca do pedido. Devolve (ok, motivo)."""
    comando = [
        "node", "promo/build.mjs",
        "--nome", campos.get("nome") or "",
        "--servico", campos.get("servico") or "",
        "--cidade", campos.get("cidade") or "",
        "--fala", campos.get("fala") or "",
        "--contato", campos.get("contato") or "",
        "--foto-url", campos.get("foto_url") or "",
        "--logo-url", campos.get("logo_url") or "",
        "--origem", "formulario",
    ]
    try:
        r = subprocess.run(comando, capture_output=True, text=True, timeout=600)
    except Exception as e:
        return False, "nao consegui rodar o gerador: %s" % type(e).__name__
    if r.returncode != 0:
        ultima = (r.stderr or r.stdout or "").strip().splitlines()
        return False, "gerador falhou: %s" % (ultima[-1][:160] if ultima else "sem saida")
    print((r.stdout or "").strip()[-400:])
    return True, None


def main():
    quando = agora()
    issues, erro = fila.ler_api()
    if issues is None:
        print("corrente: nao consegui ler as issues (%s); nada feito nesta rodada" % erro)
        return
    pecas = fila.ler_pecas()
    dono = fila.DONO

    produzidos = []
    pendentes = []

    for i in issues:
        if i.get("state") == "closed":
            continue
        campos = fila.campos_do_corpo(i.get("body"))
        titulo = i.get("title") or ""
        numero = i.get("number")
        nome = campos.get("nome") or titulo
        autor = ((i.get("user") or {}).get("login") or "").strip()

        if acha_peca(pecas, campos, titulo):
            continue
        if autor and autor.lower() != dono:
            pendentes.append({"numero": numero, "nome": nome,
                              "motivo": "aberto por %s; aguarda aprovacao do dono" % autor})
            continue
        faltam = [rotulo for rotulo, chave in fila.CAMPOS[:4]
                  if not campos.get(chave) or campos.get(chave) == "(falta)"]
        if faltam:
            pendentes.append({"numero": numero, "nome": nome,
                              "motivo": "faltam campos: " + ", ".join(faltam)})
            continue
        if len(produzidos) >= LIMITE_POR_RODADA:
            pendentes.append({"numero": numero, "nome": nome,
                              "motivo": "na fila para a proxima rodada (limite de %d peca por rodada)"
                                        % LIMITE_POR_RODADA})
            continue
        ok, motivo = produz(campos)
        if ok:
            produzidos.append({"numero": numero, "nome": nome, "quando": agora()})
            pecas = fila.ler_pecas()
        else:
            pendentes.append({"numero": numero, "nome": nome, "motivo": motivo})

    anterior = registro_anterior()
    pecas = fila.ler_pecas()
    propostas = dict(anterior)
    novas = []
    for i in issues:
        if i.get("state") == "closed":
            continue
        campos = fila.campos_do_corpo(i.get("body"))
        peca = acha_peca(pecas, campos, i.get("title") or "")
        if not peca:
            continue
        pid = peca.get("id")
        if not pid:
            continue
        if pid in propostas:
            propostas[pid]["pedido"] = {"numero": i.get("number"), "url": i.get("html_url"),
                                        "criado_em": i.get("created_at")}
            continue
        gerado_em = str(peca.get("gerado_em") or "")
        antiga = bool(gerado_em) and gerado_em[:10] < quando[:10]
        propostas[pid] = {
            "id": pid,
            "nome": (peca.get("entrada") or {}).get("nome") or i.get("title"),
            "pedido": {"numero": i.get("number"), "url": i.get("html_url"),
                       "criado_em": i.get("created_at")},
            "peca": peca.get("arquivo"),
            "estado": "gerada",
            "quando": quando,
            "origem": "preenchimento" if antiga else "corrente",
            "rotulo": "gerada no preenchimento" if antiga else "gerada no dia do pedido",
        }
        novas.append(pid)

    os.makedirs("app", exist_ok=True)
    with open(SAIDA, "w", encoding="utf-8") as f:
        json.dump({
            "gerado_em": quando,
            "regra": ("proposta gerada automaticamente quando a peca do pedido existe; "
                      "estado inicial sempre gerada, com a hora da geracao; "
                      "nada e enviado e nenhum preco e preenchido"),
            "propostas": sorted(propostas.values(), key=lambda p: str(p.get("quando") or ""), reverse=True),
            "pendentes": pendentes,
            "produzidos_nesta_rodada": produzidos,
        }, f, ensure_ascii=False, indent=1)

    print("corrente: %d propostas no registro (%d novas), %d pecas produzidas, %d pendencias"
          % (len(propostas), len(novas), len(produzidos), len(pendentes)))
    for p in produzidos:
        print("  produzido: #%s %s as %s" % (p["numero"], p["nome"], p["quando"]))
    for p in pendentes:
        print("  pendente: #%s %s — %s" % (p["numero"], p["nome"], p["motivo"]))


if __name__ == "__main__":
    main()

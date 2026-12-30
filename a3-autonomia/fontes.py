"""Alimenta o banco so com o que ja e medido no repositorio.

Fontes (todas publicadas pelo proprio relogio do repositorio):
  app/tempos.json        -> ciclos de pedido (Tr, espera, coordenacao, producao) e tempo de maquina (Tg)
  app/fila.json          -> pedidos e estado de cada um
  app/video/videos.json  -> pecas publicadas
  app/estado.json        -> verificacao das paginas (o que respondeu 200)
Nada aqui estima: campo sem dado entra NULL com estado nao_verificado.
"""
import os

import nucleo

RAIZ = nucleo.RAIZ


def _carregar():
    return {
        "tempos": nucleo.ler_json(os.path.join(RAIZ, "app", "tempos.json"), {"medicoes": []}),
        "fila": nucleo.ler_json(os.path.join(RAIZ, "app", "fila.json"), {}),
        "videos": nucleo.ler_json(os.path.join(RAIZ, "app", "video", "videos.json"), {"videos": []}),
        "estado": nucleo.ler_json(os.path.join(RAIZ, "app", "estado.json"), {}),
    }


def ciclos(con, dados):
    medicoes = dados["tempos"].get("medicoes") or []
    if not medicoes:
        return 0
    ultima = medicoes[-1]
    quando = ultima.get("medido_em")
    n = 0
    for p in ultima.get("pedidos") or []:
        if p.get("ciclo_min") is None:
            continue
        nucleo.gravar(con, "cycles", {
            "id": "ciclo-%s" % p.get("numero"), "pedido": p.get("numero"), "nome": p.get("nome"),
            "inicio": p.get("entrada"), "fim": p.get("concluido"), "duracao_min": p.get("ciclo_min"),
            "espera_min": p.get("espera_min"), "coordenacao_min": p.get("coordenacao_min"),
            "producao_min": p.get("producao_min"), "execucao": p.get("execucao"),
            "estado": nucleo.MEDIDO, "origem": "app/tempos.json", "verificado_em": quando,
        })
        nucleo.gravar(con, "time_logs", {
            "id": "tr-ciclo-%s" % p.get("numero"), "ciclo_id": "ciclo-%s" % p.get("numero"),
            "conexao_id": None, "tipo": "Tr", "minutos": p.get("ciclo_min"), "janela_h": None,
            "quando": quando, "estado": nucleo.MEDIDO, "origem": "app/tempos.json", "verificado_em": quando,
        })
        n += 1
    return n


def tempo_de_maquina(con, dados):
    medicoes = dados["tempos"].get("medicoes") or []
    if not medicoes:
        return 0
    g = medicoes[-1].get("tempo_gasto") or {}
    quando = g.get("medido_em")
    minutos = g.get("minutos_execucao_24h")
    nucleo.gravar(con, "time_logs", {
        "id": "tg-janela-24h", "ciclo_id": None, "conexao_id": None, "tipo": "Tg",
        "minutos": minutos, "janela_h": g.get("janela_h", 24), "quando": quando,
        "estado": nucleo.MEDIDO if minutos is not None else nucleo.NAO_VERIFICADO,
        "origem": "app/tempos.json:tempo_gasto", "verificado_em": quando,
    })
    # tempo organico: nao existe conexao ativa registrada, entao fica NULL com motivo
    nucleo.gravar(con, "time_logs", {
        "id": "to-janela-24h", "ciclo_id": None, "conexao_id": None, "tipo": "To",
        "minutos": None, "janela_h": g.get("janela_h", 24), "quando": quando,
        "estado": nucleo.NAO_VERIFICADO, "origem": "sem conexao ativa registrada",
        "verificado_em": quando,
    })
    return 1


def eventos(con, dados):
    quando = dados["videos"].get("atualizado_em")
    n = 0
    for v in dados["videos"].get("videos") or []:
        nucleo.gravar(con, "events", {
            "id": "peca-%s" % v.get("id"), "tipo": "peca", "referencia": v.get("id"),
            "quando": v.get("gerado_em"), "descricao": (v.get("titulo") or "")[:200],
            "estado": nucleo.MEDIDO if v.get("arquivo") else nucleo.NAO_VERIFICADO,
            "origem": "app/video/videos.json", "verificado_em": quando,
        })
        n += 1
    for p in (dados["fila"].get("pedidos") or []):
        nucleo.gravar(con, "events", {
            "id": "pedido-%s" % p.get("numero"), "tipo": "pedido", "referencia": str(p.get("numero")),
            "quando": p.get("entrada"), "descricao": (p.get("nome") or "")[:200],
            "estado": nucleo.MEDIDO, "origem": "app/fila.json",
            "verificado_em": dados["fila"].get("lido_em"),
        })
        n += 1
    return n


def evidencias(con, dados):
    base = "https://a3ecossistema.github.io/a3-rodadas/app/"
    itens = [
        ("tempos", base + "tempos.json", (dados["tempos"].get("medicoes") or [{}])[-1].get("medido_em"), "tr,tg,f"),
        ("fila", base + "fila.json", dados["fila"].get("lido_em"), "pedidos"),
        ("pecas", base + "video/videos.json", dados["videos"].get("atualizado_em"), "pecas"),
        ("estado", base + "estado.json", dados["estado"].get("gerado_em"), "paginas"),
        ("pedido-1", "https://github.com/a3ecossistema/a3-rodadas/issues/1", "2026-12-29T05:10:42Z", "primeiro pedido real"),
    ]
    for nome, url, quando, sobre in itens:
        nucleo.gravar(con, "evidence", {
            "id": "ev-%s" % nome, "sobre": sobre, "url": url, "medido_em": quando, "valor": None,
            "estado": nucleo.MEDIDO if quando else nucleo.NAO_VERIFICADO, "origem": url,
        })
    return len(itens)


def rodar(con):
    dados = _carregar()
    for tabela in ("cycles", "time_logs", "events", "evidence", "friction", "metrics"):
        nucleo.limpar(con, tabela)
    contagem = {
        "ciclos": ciclos(con, dados),
        "tempo_de_maquina": tempo_de_maquina(con, dados),
        "eventos": eventos(con, dados),
        "evidencias": evidencias(con, dados),
    }
    con.commit()
    return contagem

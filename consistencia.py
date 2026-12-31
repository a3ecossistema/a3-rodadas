#!/usr/bin/env python3
"""Confere o app/video/videos.json contra os arquivos do repositório.

Pega o que a checagem de URL nao pega sozinha: entrada apontando para arquivo
que nao existe, arquivo publicado sem entrada, poster faltando e peca sem fundo
nenhum. Escreve app/consistencia.json e app/consistencia.html. Sem rede, sem gasto.
"""
import json
import os
from datetime import datetime, timezone

VIDEO = "app/video"
REGISTRO = os.path.join(VIDEO, "videos.json")
SAIDA_JSON = "app/consistencia.json"
SAIDA_HTML = "app/consistencia.html"


def conferir():
    problemas = []
    if not os.path.exists(REGISTRO):
        return {"entradas": 0, "arquivos": 0,
                "problemas": [{"tipo": "registro ausente", "id": "",
                               "detalhe": "app/video/videos.json não existe"}]}
    try:
        dados = json.load(open(REGISTRO, encoding="utf-8"))
    except Exception as e:
        return {"entradas": 0, "arquivos": 0,
                "problemas": [{"tipo": "registro ilegivel", "id": "",
                               "detalhe": "%s: %s" % (type(e).__name__, e)}]}

    arquivos = sorted(f for f in os.listdir(VIDEO) if f.endswith(".mp4")) if os.path.isdir(VIDEO) else []
    registrados = set()
    entradas = 0
    for v in dados.get("videos", []):
        vid = v.get("id") or ""
        entradas += 1
        registrados.add("%s.mp4" % vid)
        if not os.path.exists(os.path.join(VIDEO, "%s.mp4" % vid)):
            problemas.append({"tipo": "entrada sem arquivo", "id": vid,
                              "detalhe": "o registro lista %s, mas app/video/%s.mp4 não existe" % (vid, vid)})
        poster = v.get("poster") or ""
        if "/app/" in poster:
            rel = "app/" + poster.split("/app/")[-1]
            if not os.path.exists(rel):
                problemas.append({"tipo": "poster sem arquivo", "id": vid,
                                  "detalhe": "o poster %s não existe" % rel})
        # a regra de fundo vale para as pecas do gerador atual; as antigas do blog
        # usam outro caminho de fundo e nao entram nesta conta
        if (v.get("versao_tecnica") or 0) >= 8:
            tem_fundo = (bool(v.get("tem_imagem")) or bool(v.get("fundo_gerado"))
                         or bool((v.get("foto") or {}).get("usada"))
                         or os.path.exists("promo/fundos/%s.jpg" % vid))
            if not tem_fundo:
                problemas.append({"tipo": "peca sem fundo", "id": vid,
                                  "detalhe": "nem foto do negocio, nem fundo gerado, nem imagem do lote"})
    for a in arquivos:
        if a not in registrados:
            problemas.append({"tipo": "arquivo sem entrada", "id": a[:-4],
                              "detalhe": "app/video/%s não está no videos.json" % a})
    return {"entradas": entradas, "arquivos": len(arquivos), "problemas": problemas}


def pagina(estado):
    linhas = []
    linhas.append("<!doctype html><html lang=pt-BR><meta charset=utf-8>")
    linhas.append("<meta name=viewport content='width=device-width,initial-scale=1'>")
    linhas.append("<title>Consistência do registro A3</title>")
    linhas.append('<link rel="canonical" href="https://a3ecossistema.github.io/a3-rodadas/app/consistencia.html">')
    linhas.append("<style>body{font:16px/1.5 system-ui,sans-serif;max-width:62rem;margin:2rem auto;padding:0 1rem;color:#111}"
                  "table{border-collapse:collapse;width:100%;margin:1rem 0}th,td{text-align:left;padding:.35rem .5rem;"
                  "border-bottom:1px solid #ddd;font-size:.92rem}.falha{background:#fff1f0}.ok{color:#0a7a33}"
                  ".ruim{color:#b00020}code{font-size:.85em}</style>")
    linhas.append("<h1>Consistencia do registro</h1>")
    linhas.append("<p>O <code>videos.json</code> conferido contra os arquivos do repositório. Roda no relógio do GitHub Actions. Última passada: <b>%s</b>.</p>" % estado["gerado_em"])
    linhas.append("<p>%d entradas no registro, %d arquivos MP4 em app/video, <b>%d problemas</b>.</p>"
                  % (estado["entradas"], estado["arquivos"], len(estado["problemas"])))
    if estado["problemas"]:
        linhas.append("<table><tr><th>Tipo</th><th>Peca</th><th>Detalhe</th></tr>")
        for p in estado["problemas"]:
            linhas.append("<tr class=falha><td class=ruim>%s</td><td>%s</td><td>%s</td></tr>"
                          % (p["tipo"], p["id"], p["detalhe"]))
        linhas.append("</table>")
    else:
        linhas.append("<p class=ok>Tudo bate: toda entrada tem arquivo, todo arquivo tem entrada, "
                      "todo poster existe e toda peca do gerador atual tem fundo.</p>")
    linhas.append("<p><a href='consistencia.json'>consistencia.json</a> - <a href='manutencao.html'>manutencao</a> - <a href='./'>app</a></p>")
    open(SAIDA_HTML, "w", encoding="utf-8").write("\n".join(linhas))


def main():
    agora = datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")
    r = conferir()
    estado = {"gerado_em": agora,
              "regra": "Toda entrada do videos.json tem arquivo, todo arquivo tem entrada, todo poster existe e toda peca do gerador atual tem fundo.",
              "entradas": r["entradas"], "arquivos": r["arquivos"], "problemas": r["problemas"]}
    json.dump(estado, open(SAIDA_JSON, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    pagina(estado)
    print("consistencia: %d entradas, %d arquivos, %d problemas" % (estado["entradas"], estado["arquivos"], len(estado["problemas"])))
    for p in estado["problemas"]:
        print("PROBLEMA", p["tipo"], p["id"], p["detalhe"])


if __name__ == "__main__":
    main()

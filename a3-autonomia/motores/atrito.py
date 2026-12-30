"""Motor de atrito: f_i = (espera + coordenacao) / duracao do ciclo.

Faixas configuraveis; o padrao e o mesmo que o painel usa.
"""
import nucleo

FAIXAS = [(0.0, 0.5, "f < 0,5"), (0.5, 0.8, "0,5 a 0,8"), (0.8, 1.01, "f > 0,8")]


def faixa_de(f, faixas=None):
    for lo, hi, nome in (faixas or FAIXAS):
        if lo <= f < hi:
            return nome
    return None


def rodar(con, faixas=None):
    ciclos = [dict(r) for r in con.execute("SELECT * FROM cycles")]
    linhas, valores = [], []
    for c in ciclos:
        dur = c["duracao_min"]
        if not dur:
            continue
        espera = c["espera_min"] or 0.0
        coord = c["coordenacao_min"] or 0.0
        f = round((espera + coord) / dur, 3)
        valores.append(f)
        nucleo.gravar(con, "friction", {
            "id": "atrito-%s" % c["id"], "ciclo_id": c["id"],
            "espera_min": espera, "coordenacao_min": coord, "duracao_min": dur,
            "f": f, "faixa": faixa_de(f, faixas),
            "estado": nucleo.MEDIDO, "origem": "app/tempos.json", "verificado_em": c["verificado_em"],
        })
        linhas.append({"ciclo": c["id"], "f": f, "faixa": faixa_de(f, faixas)})
    contagem = {}
    for _, _, nome in (faixas or FAIXAS):
        contagem[nome] = sum(1 for v in valores if faixa_de(v, faixas) == nome)
    return {
        "por_ciclo": linhas,
        "f_medio": round(sum(valores) / len(valores), 3) if valores else None,
        "faixas": contagem,
        "faixas_configuradas": [{"de": lo, "ate": hi, "nome": nome} for lo, hi, nome in (faixas or FAIXAS)],
        "estado": nucleo.MEDIDO if valores else nucleo.NAO_VERIFICADO,
        "origem": "app/tempos.json",
    }

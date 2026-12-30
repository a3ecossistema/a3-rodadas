"""Motor de atrito: f_i = (espera + coordenacao) / duracao do ciclo.

Faixas configuraveis; o padrao e o mesmo que o painel usa.
"""
import nucleo

# faixas do spec: propostas e configuraveis, nao resultados medidos
FAIXAS = [(0.0, 0.2, "baixo (0 a 20%)"), (0.2, 0.5, "moderado (20 a 50%)"),
          (0.5, 0.8, "alto (50 a 80%)"), (0.8, 1.01, "critico (80 a 100%)")]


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

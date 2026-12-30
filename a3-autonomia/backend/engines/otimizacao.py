"""Motor de otimizacao: dTo = g(N) - k[f(N) + N*f'(N)] e o ponto N*.

g(N)  = ganho marginal de tempo organico por conexao nova (precisa de receita/alcance por conexao)
k     = custo de coordenacao por conexao (minutos de coordenacao por conexao ativa)
f(N)  = atrito medio com N conexoes
N*    = N em que g(N) = k[f(N) + N*f'(N)]

Sem receita comprovada e sem conexoes medidas, g(N) e k sao None: o motor
devolve n_estrela None e o motivo escrito. Nada de otimo inventado.
"""
import nucleo

PASSO = 1
LIMITE_N = 200


def delta_to(n, g, k, f, df):
    if None in (g, k, f, df):
        return None
    return round(g - k * (f + n * df), 3)


def rodar(con):
    ativas = con.execute("SELECT COUNT(*) AS n FROM connections WHERE status='ativa'").fetchone()["n"]
    receita = con.execute("SELECT COUNT(*) AS n, SUM(valor_brl) AS total FROM revenue WHERE comprovado=1").fetchone()
    coord = con.execute("SELECT SUM(minutos) AS m FROM time_logs WHERE tipo='Tg'").fetchone()["m"]
    f_medio = con.execute("SELECT AVG(f) AS f FROM friction").fetchone()["f"]

    g = None
    k = None
    motivo = []
    if not receita["n"]:
        motivo.append("sem receita comprovada por conexao (numerador do ganho e zero)")
    if not ativas:
        motivo.append("sem conexao ativa medida (nao ha custo k por conexao)")
    if coord is None or not ativas:
        motivo.append("sem minutos de coordenacao por conexao")
    if receita["n"] and ativas:
        g = round((receita["total"] or 0) / ativas, 3)
        k = round(coord / ativas, 3)

    return {
        "N": ativas,
        "g_N": g,
        "k": k,
        "f_N": round(f_medio, 3) if f_medio is not None else None,
        "delta_To": delta_to(ativas, g, k, f_medio, None),
        "n_estrela": None,
        "estado": nucleo.MEDIDO if (g is not None and k is not None) else nucleo.NAO_VERIFICADO,
        "motivo": "; ".join(motivo) if motivo else None,
        "formula": "dTo = g(N) - k[f(N) + N*f'(N)]",
    }

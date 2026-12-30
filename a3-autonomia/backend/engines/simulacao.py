"""Motor de simulacao: expansao da rede e entrada/saida de conexoes.

Tudo que sai daqui e SIMULADO. Nenhum numero deste motor alimenta o painel dos
tres tempos: la so entra medicao. Modelo quadratico ilustrativo, sem calibracao
real: as unidades sao abstratas de capacidade, como o spec manda escrever.

f(N) = atrito_base + crescimento * N      (atrito cresce linear com a rede)
f'(N) = crescimento
dTo(N) = g - k * [f(N) + N * f'(N)]
N* onde g = k * [f(N*) + N* * f'(N*)]  ->  N* = (g/k - atrito_base) / (2 * crescimento)
"""
import nucleo

PADROES = {
    "conexoes_atuais": 20,
    "atrito_base": 10.0,      # % de atrito da primeira conexao
    "crescimento_atrito": 2.0,  # pontos percentuais por conexao
    "ganho_por_conexao": 12.0,  # unidades abstratas de capacidade por conexao
    "custo_coordenacao": 3.0,   # k: custo marginal de coordenacao por conexao
    "tempo_disponivel_h": 12.0,
}
NOTA = ("unidades abstratas de capacidade; modelo quadratico ilustrativo, "
        "sem calibracao real e sem piso produtivo validado")


def _f(n, atrito_base, crescimento):
    return (atrito_base + crescimento * n) / 100.0


def delta_to(n, ganho, custo, atrito_base, crescimento):
    f = _f(n, atrito_base, crescimento)
    df = crescimento / 100.0
    return round(ganho - custo * (f + n * df), 3)


def n_estrela(ganho, custo, atrito_base, crescimento):
    if not crescimento or custo <= 0:
        return None
    n = (ganho / custo - atrito_base / 100.0) / (2 * crescimento / 100.0)
    return round(n, 1) if n > 0 else None


def expansao(params=None):
    p = dict(PADROES)
    p.update(params or {})
    curva = []
    for n in range(0, 61):
        curva.append({"N": n, "f": round(_f(n, p["atrito_base"], p["crescimento_atrito"]), 3),
                      "delta_To": delta_to(n, p["ganho_por_conexao"], p["custo_coordenacao"],
                                           p["atrito_base"], p["crescimento_atrito"])})
    est = n_estrela(p["ganho_por_conexao"], p["custo_coordenacao"], p["atrito_base"], p["crescimento_atrito"])
    return {
        "tipo": "expansao",
        "parametros": p,
        "curva": curva,
        "N_atual": p["conexoes_atuais"],
        "delta_To_atual": delta_to(p["conexoes_atuais"], p["ganho_por_conexao"], p["custo_coordenacao"],
                                   p["atrito_base"], p["crescimento_atrito"]),
        "N_otimo_simulado": est,
        "nota": NOTA,
        "estado": nucleo.SIMULADO,
        "selo": "SIMULADO",
        "origem": "motor de simulacao (parametros do usuario)",
    }


def entrada_saida(acao, params=None, n=None):
    p = dict(PADROES)
    p.update(params or {})
    n = p["conexoes_atuais"] if n is None else n
    base = delta_to(n, p["ganho_por_conexao"], p["custo_coordenacao"], p["atrito_base"], p["crescimento_atrito"])
    hipotese = ""
    if acao == "adicionar":
        novo = delta_to(n + 1, p["ganho_por_conexao"], p["custo_coordenacao"], p["atrito_base"], p["crescimento_atrito"])
        hipotese = "a conexao nova entra com o atrito base e soma o ganho marginal por conexao"
    elif acao == "remover":
        novo = delta_to(max(0, n - 1), p["ganho_por_conexao"], p["custo_coordenacao"], p["atrito_base"], p["crescimento_atrito"])
        hipotese = "a conexao removida deixa de custar coordenacao e deixa de gerar ganho"
    elif acao == "automatizar":
        novo = delta_to(n, p["ganho_por_conexao"], p["custo_coordenacao"], p["atrito_base"] * 0.5, p["crescimento_atrito"])
        hipotese = "automatizar corta metade do atrito base da conexao, sem mudar o ganho"
    elif acao == "reduzir_espera":
        novo = delta_to(n, p["ganho_por_conexao"], p["custo_coordenacao"], p["atrito_base"] * 0.8, p["crescimento_atrito"])
        hipotese = "reduzir a espera corta 20% do atrito base"
    elif acao == "reduzir_coordenacao":
        novo = delta_to(n, p["ganho_por_conexao"], p["custo_coordenacao"] * 0.7, p["atrito_base"], p["crescimento_atrito"])
        hipotese = "reduzir a coordenacao corta 30% do custo k por conexao"
    elif acao == "substituir_humano":
        novo = delta_to(n, p["ganho_por_conexao"], p["custo_coordenacao"] * 0.4, p["atrito_base"], p["crescimento_atrito"])
        hipotese = "trocar intervencao humana por software corta 60% do custo k"
    elif acao == "padronizar":
        novo = delta_to(n, p["ganho_por_conexao"], p["custo_coordenacao"], p["atrito_base"], p["crescimento_atrito"] * 0.5)
        hipotese = "padronizar interfaces desacelera o crescimento do atrito pela metade"
    else:
        raise ValueError("acao desconhecida: %s" % acao)
    return {
        "tipo": "entrada_saida",
        "acao": acao,
        "N": n,
        "delta_To_antes": base,
        "delta_To_depois": novo,
        "variacao": round(novo - base, 3),
        "impacto_min_dia": round((novo - base) * 60, 1),
        "hipotese": hipotese,
        "nota": NOTA,
        "estado": nucleo.SIMULADO,
        "selo": "SIMULADO",
        "origem": "motor de simulacao (parametros do usuario)",
    }

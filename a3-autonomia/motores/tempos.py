"""Motor de tempos: Tr (tempo real do ciclo), Tg (tempo gasto de maquina) e To (tempo organico).

Cada numero sai com estado epistemologico. Sem dado, o valor e None e o estado
diz o motivo: nunca zero inventado.
"""
import nucleo


def _estat(valores):
    valores = sorted(v for v in valores if v is not None)
    if not valores:
        return None, None
    n = len(valores)
    mediana = valores[n // 2] if n % 2 else round((valores[n // 2 - 1] + valores[n // 2]) / 2, 1)
    pos = min(n - 1, int(round(0.95 * (n - 1))))
    return mediana, valores[pos]


TEMPO_DISPONIVEL_H = 12.0  # parametro do spec (12 h/dia), editavel no painel


def rodar(con):
    ciclos = [dict(r) for r in con.execute("SELECT * FROM cycles")]
    trs = [c["duracao_min"] for c in ciclos]
    mediana, p95 = _estat(trs)

    # Tg do spec: soma de f_i * duracao_i nos ciclos do periodo (tempo consumido pelo sistema)
    atritos = {r["ciclo_id"]: r["f"] for r in con.execute("SELECT ciclo_id, f FROM friction")}
    tg_ciclos = 0.0
    tem_ciclo_com_f = False
    for c in ciclos:
        f = atritos.get(c["id"])
        if f is None or c["duracao_min"] is None:
            continue
        tg_ciclos += f * c["duracao_min"]
        tem_ciclo_com_f = True
    tempo_disponivel = round(TEMPO_DISPONIVEL_H * 60, 1)
    to_min = round(tempo_disponivel - tg_ciclos, 1) if tem_ciclo_com_f else None

    tg = con.execute("SELECT minutos, janela_h, quando FROM time_logs WHERE tipo='Tg'").fetchone()
    to = con.execute("SELECT minutos, estado, origem FROM time_logs WHERE tipo='To'").fetchone()

    # por conexao: so existe quando houver ciclo ligado a conexao
    por_conexao = [dict(r) for r in con.execute(
        "SELECT conexao_id, COUNT(*) AS n, ROUND(AVG(minutos),1) AS media FROM time_logs "
        "WHERE tipo='Tr' AND conexao_id IS NOT NULL GROUP BY conexao_id")]

    saida = {
        "Tr": {
            "por_ciclo": [{"ciclo": c["id"], "minutos": c["duracao_min"]} for c in ciclos],
            "por_periodo_24h": {"mediana_min": mediana, "p95_min": p95, "n": len(trs)},
            "total_min": round(sum(trs), 1) if trs else None,
            "por_conexao": por_conexao,
            "estado": nucleo.MEDIDO if trs else nucleo.NAO_VERIFICADO,
            "origem": "app/tempos.json",
        },
        "Tg": {
            "minutos": round(tg_ciclos, 1) if tem_ciclo_com_f else None,
            "formula": "soma(f_i * duracao_i) dos ciclos do periodo",
            "tempo_disponivel_min": tempo_disponivel,
            "tempo_disponivel_h": TEMPO_DISPONIVEL_H,
            "maquina_24h_min": tg["minutos"] if tg else None,
            "maquina_estado": nucleo.MEDIDO if (tg and tg["minutos"] is not None) else nucleo.NAO_VERIFICADO,
            "medido_em": tg["quando"] if tg else None,
            "estado": nucleo.MEDIDO if tem_ciclo_com_f else nucleo.NAO_VERIFICADO,
            "origem": "app/tempos.json (ciclos e atrito)",
            "nota": "modelo simplificado com ciclos iguais e sem sobreposicao de tempo humano",
        },
        "To": {
            "minutos": to_min,
            "formula": "tempo_disponivel - Tg",
            "tempo_disponivel_min": tempo_disponivel,
            "estado": nucleo.MEDIDO if to_min is not None else nucleo.NAO_VERIFICADO,
            "motivo": None if to_min is not None else "sem ciclo com atrito medido para calcular Tg",
            "origem": "motor de tempos",
        },
    }
    return saida

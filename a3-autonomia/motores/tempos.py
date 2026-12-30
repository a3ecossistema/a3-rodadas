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


def rodar(con):
    ciclos = [dict(r) for r in con.execute("SELECT * FROM cycles")]
    trs = [c["duracao_min"] for c in ciclos]
    mediana, p95 = _estat(trs)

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
            "minutos": tg["minutos"] if tg else None,
            "janela_h": tg["janela_h"] if tg else None,
            "medido_em": tg["quando"] if tg else None,
            "estado": nucleo.MEDIDO if (tg and tg["minutos"] is not None) else nucleo.NAO_VERIFICADO,
            "origem": "app/tempos.json:tempo_gasto",
        },
        "To": {
            "minutos": None,
            "estado": nucleo.NAO_VERIFICADO,
            "motivo": "nenhuma conexao ativa registrada gera alcance organico medivel",
            "origem": to["origem"] if to else None,
        },
    }
    return saida

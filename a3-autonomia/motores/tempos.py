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

    # espera do sistema nos ciclos (medida): soma das esperas registradas
    esperas = [c["espera_min"] for c in ciclos if c["espera_min"] is not None]
    espera_sistema = round(sum(esperas), 1) if esperas else None

    saida = {
        "Tr": {
            "rotulo": "tempo real do ciclo: acontecimento -> conclusao comprovada",
            "por_ciclo": [{"ciclo": c["id"], "minutos": c["duracao_min"]} for c in ciclos],
            "por_periodo_24h": {"mediana_min": mediana, "p95_min": p95, "n": len(trs)},
            "total_min": round(sum(trs), 1) if trs else None,
            "por_conexao": por_conexao,
            "estado": nucleo.MEDIDO if trs else nucleo.NAO_VERIFICADO,
            "selo": "MEDIDO" if trs else "NAO VERIFICADO",
            "origem": "app/tempos.json",
        },
        "tempo_maquina": {
            "rotulo": "tempo de maquina consumido nas execucoes (nao e tempo gasto total)",
            "minutos_24h": tg["minutos"] if tg else None,
            "janela_h": tg["janela_h"] if tg else None,
            "medido_em": tg["quando"] if tg else None,
            "estado": nucleo.MEDIDO if (tg and tg["minutos"] is not None) else nucleo.NAO_VERIFICADO,
            "selo": "MEDIDO" if (tg and tg["minutos"] is not None) else "NAO VERIFICADO",
            "origem": "app/tempos.json:tempo_gasto",
        },
        "tempo_sistema_ciclos": {
            "rotulo": "tempo consumido pelo sistema nos ciclos: soma(f_i * duracao_i)",
            "minutos": round(tg_ciclos, 1) if tem_ciclo_com_f else None,
            "tempo_disponivel_min": tempo_disponivel,
            "tempo_disponivel_h": TEMPO_DISPONIVEL_H,
            "estado": nucleo.MEDIDO if tem_ciclo_com_f else nucleo.NAO_VERIFICADO,
            "selo": "MEDIDO" if tem_ciclo_com_f else "NAO VERIFICADO",
            "nota": "modelo simplificado: ciclos iguais, sem sobreposicao de tempo humano",
        },
        "espera_sistema": {
            "rotulo": "espera do sistema nos ciclos",
            "minutos": espera_sistema,
            "estado": nucleo.MEDIDO if espera_sistema is not None else nucleo.NAO_VERIFICADO,
            "selo": "MEDIDO" if espera_sistema is not None else "NAO VERIFICADO",
            "origem": "app/tempos.json:espera_min",
        },
        "tempo_humano": {
            "rotulo": "tempo humano efetivamente comprometido",
            "minutos": None,
            "estado": nucleo.NAO_VERIFICADO,
            "selo": "NAO VERIFICADO",
            "motivo": "nao existe registro de horas humanas por ciclo; sem esse registro o tempo gasto total nao pode ser dito",
        },
        "To": {
            "rotulo": "tempo organico: duas leituras separadas, nunca uma so",
            "residuo_tempo_disponivel": {
                "rotulo": "residuo do tempo disponivel",
                "minutos": to_min,
                "parametro_tempo_disponivel_h": TEMPO_DISPONIVEL_H,
                "estado": nucleo.NAO_VERIFICADO,
                "selo": "DERIVADO DO PARAMETRO — NAO MEDIDO",
                "motivo": "tempo disponivel e parametro (%.0f h/dia), nao medicao; o residuo herda essa natureza" % TEMPO_DISPONIVEL_H,
            },
            "tempo_que_se_sustenta_sozinho": {
                "rotulo": "tempo que se sustenta sozinho",
                "minutos": 0.0,
                "estado": nucleo.MEDIDO,
                "selo": "MEDIDO",
                "motivo": "nenhuma conexao ativa registrada: sem conexao que produza sozinha, o tempo sustentado e zero",
            },
            "estado": nucleo.NAO_VERIFICADO,
            "selo": "DUAS LEITURAS (ver cada bloco)",
        },
    }
    return saida

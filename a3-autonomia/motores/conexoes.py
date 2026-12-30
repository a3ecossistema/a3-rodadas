"""Motor de conexoes: identidade por conexao, status e dependencias.

Sem conexao registrada o motor devolve None e diz o que falta, em vez de zero.
"""
import nucleo


def rodar(con):
    conexoes = [dict(r) for r in con.execute("SELECT * FROM connections")]
    deps = [dict(r) for r in con.execute("SELECT * FROM dependencies")]
    por_status = {}
    for c in conexoes:
        por_status[c["status"]] = por_status.get(c["status"], 0) + 1
    ativas = [c for c in conexoes if c["status"] == "ativa"]
    return {
        "total": len(conexoes) if conexoes else None,
        "ativas": len(ativas) if conexoes else None,
        "por_status": por_status,
        "dependencias": len(deps) if deps else None,
        "lista": conexoes,
        "estado": nucleo.MEDIDO if conexoes else nucleo.NAO_VERIFICADO,
        "motivo": None if conexoes else "nenhuma conexao registrada no banco: nao ha identidade, status nem dependencia a medir",
        "origem": "tabela connections",
    }

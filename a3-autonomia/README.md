# Motor de autonomia temporal e economica (fatia 1: motores e banco)

Roda dentro do repositorio que ja existe. Python puro de biblioteca padrao, SQLite, zero gasto, nenhum servidor.

## O que roda de verdade hoje

`python3 a3-autonomia/build.py` (o workflow "Estado das oito etapas" roda isso de hora em hora):

1. le o que ja e medido no repositorio (`app/tempos.json`, `app/fila.json`, `app/video/videos.json`, `app/estado.json`);
2. grava no banco `a3-autonomia/dados/a3.db` (SQLite, 12 tabelas);
3. roda os cinco motores e grava `a3-autonomia/dados/relatorio.json`.

Nenhum numero e digitado a mao. Campo sem dado fica **NULL** com estado `nao_verificado` e o motivo escrito. Zero so entra quando zero foi medido.

## As 12 tabelas

`cycles`, `connections`, `events`, `time_logs`, `friction`, `dependencies`, `simulations`, `decisions`, `evidence`, `revenue`, `commands`, `metrics`.

Toda tabela carrega `estado` (`medido` | `nao_verificado` | `hipotese` | `simulado`), `origem` (de onde veio o dado) e, quando cabe, `verificado_em`. O nucleo recusa gravar registro sem origem ou com estado fora dessa lista.

## Motores

| arquivo | o que calcula | estado hoje |
|---|---|---|
| `motores/tempos.py` | Tr por ciclo, por periodo e total; Tg (tempo de maquina); To (tempo organico) | Tr e Tg **medidos**; To **nao verificado** (nenhuma conexao ativa registrada) |
| `motores/atrito.py` | f_i = (espera + coordenacao) / duracao do ciclo, com faixas configuraveis | **medido** (1 ciclo: f = 0,965) |
| `motores/conexoes.py` | identidade por conexao, status, dependencias | **nao verificado**: nenhuma conexao registrada |
| `motores/otimizacao.py` | dTo = g(N) - k[f(N) + N*f'(N)] e N* | **nao verificado**: g(N) e k precisam de receita comprovada e de conexoes medidas |
| `motores/economia.py` | receita, custo, margem, produtividade, autonomia, eficiencia | produtividade **medida** (pecas da janela / horas de maquina); receita, margem e autonomia **nao verificadas** |

### Definicoes que este codigo assume (HIPOTESE ate o spec confirmar)

- **Tr** tempo real: da chegada do pedido a conclusao comprovada (peca publicada com URL).
- **Tg** tempo gasto: minutos de maquina consumidos (duracao de job no GitHub Actions) mais tempo humano registrado. Tempo humano ainda nao tem registro.
- **To** tempo organico: tempo em que uma conexao ativa produz alcance ou resultado sem custo marginal. Sem conexao ativa, nao ha o que medir.
- **g(N)** ganho marginal por conexao nova; **k** custo de coordenacao por conexao; **N*** ponto em que g(N) = k[f(N) + N*f'(N)].
- **Autonomia** = resultado economico comprovado / tempo humano consumido. Hoje o numerador e zero: sem receita comprovada, o motor devolve `null` com o motivo.

## API sem servidor (fatia 2)

O Pages e estatico: nao existe servidor para receber POST. Entao:

- **GET** vira arquivo JSON gerado pelo mesmo build: `api/tempos.json`, `api/atrito.json`, `api/conexoes.json`,
  `api/ciclos.json`, `api/receita.json`, `api/ponto-otimo.json`. Cada um carrega `recurso`, `gerado_em`, `estado`,
  `origem` e `dados`, e diz na propria cara que nao e servidor.
- **POST** nao existe como POST: pedido entra como issue no repositorio, execucao entra como `workflow_dispatch`.
  Nenhuma credencial fica em pagina publica. O que isso impede: escrita por outro software em tempo real e
  resposta sincrona; qualquer escrita passa pelo GitHub (issue ou disparo).

## Definicoes do spec aplicadas

- `Tg = soma(f_i * duracao_i)` nos ciclos do periodo; `To = tempo_disponivel - Tg`, com tempo disponivel de 12 h/dia
  (parametro). Os minutos de maquina das execucoes continuam medidos e aparecem separados como `maquina_24h_min`,
  porque sao outra coisa: tempo de maquina nao e tempo humano comprometido.
- Faixas de atrito do spec: 0 a 20% baixo, 20 a 50% moderado, 50 a 80% alto, 80 a 100% critico. Propostas e
  configuraveis, nao resultados medidos.

## O que ficou de fora desta fatia, e por que

- **API REST (fatia 2):** o Pages e estatico, nao existe servidor para receber POST. Os GET vao virar arquivos JSON gerados pelo workflow (`/api/tempos.json`, `/api/atrito.json`, ...). Os POST ja tem caminho sem servidor: pedido entra por issue, execucao entra por `workflow_dispatch`.
- **Console e simuladores (fatia 3):** parser deterministico dos comandos e simuladores marcados SIMULADO. Nada de simulacao apresentada como medicao.
- **Receita, conexoes e decisoes:** as tabelas existem e ficam vazias ate existir dado real. Inventar linha ali seria mentir no banco.

## Como rodar

```
python3 a3-autonomia/build.py
```

Sem dependencia externa, sem rede: le apenas arquivos do proprio repositorio.

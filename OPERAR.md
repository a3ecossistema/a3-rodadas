# Como operar o site sem ninguém no meio

Este arquivo é para quem for mexer no site depois. Ele diz o que roda sozinho, o que é escrito à mão, como publicar sem desfazer o que já está no ar e como conferir que o número na tela é verdadeiro.

## 1. O que roda sozinho

| Quem | Quando | O que grava |
| --- | --- | --- |
| `.github/workflows/estado.yml` | de hora em hora, e a cada issue aberta ou fechada | fila, peças, propostas, fechamento do dia, espera, blog, cidades, sitemap, guarda de qualidade, malha de links |
| `.github/workflows/manutencao.yml` | de hora em hora, no minuto 20 | `app/manutencao.json` e `app/manutencao.html`: confere todas as URLs públicas, uma a uma |

A manutenção tem um dono só: o `manutencao.yml`. O `estado.yml` já rodou essa conferência também e jogava o resultado fora, porque a lista de commit dele não incluía o `.json`; isso foi removido em 31/12/2026.

## 2. Páginas geradas e páginas escritas à mão

Antes de editar qualquer página, confira esta lista. Editar o HTML de uma página gerada é trabalho perdido: a rodada seguinte reescreve o arquivo.

Geradas (edite o `.py`, nunca o `.html`):

| Página | Gerador |
| --- | --- |
| `app/estado.html` | `etapas.py` |
| `app/guias.html` | `guias.py` |
| `app/espera.html` | `espera.py` |
| `app/fechamento.html` | `fechamento.py` |
| `app/tempos.html` | `tempos.py` |
| `app/consistencia.html` | `consistencia.py` |
| `app/producao.html` | `producao.py` |
| `app/falhas.html` | `falhas.py` |
| `app/manutencao.html` | `manutencao.py` |
| `app/fila.html` | `fila.py` |
| `app/como-funciona.html` | `explicar.py` |
| `app/blog.html` | `blog_site.py` |
| `app/qualidade.html` | `qualidade.py` |
| `app/cidades/*.html` | `expandir.py` |

Mantidas à mão (edite o `.html`): `app/index.html`, `app/pedidos.html`, `app/pedido.html`, `app/peca.html`, `app/busca.html`, `app/instagram.html`, `app/console.html`, `app/painel.html` e `app/sw.js`. Todas estão na lista `pagina_manual` do `estado.yml`, que faz a rodada pegar a versão da `main` antes de commitar.

## 3. Publicar uma página mantida à mão

1. Publique o arquivo em `https://github.com/a3ecossistema/a3-rodadas/upload/main/app` e confirme o commit.
2. Dispare a rodada: `Actions` → `estado` → `Run workflow`. (Issue aberta ou fechada também dispara.)
3. Espere a rodada terminar verde. O Pages leva cerca de 2 minutos depois do commit para servir a versão nova.
4. Confira nos dois lugares, sempre: o arquivo em `main` (API `contents`, ou `git show origin/main:app/pagina.html`) e a página no ar com `?cb=` no fim da URL, para furar o cache do service worker.

Página que abre com 200 não é prova de nada. A prova é uma marca de conteúdo que só existe se o arquivo estiver certo (uma frase nova, um número novo).

## 4. O caminho do pedido

1. O pedido chega como issue (ou é colado em `app/pedido.html`, que monta o texto e o link).
2. A rodada produz a peça e grava a proposta.
3. `app/fila.html` mostra o pedido, a peça, a proposta e o botão de mandar no WhatsApp.
4. Depois de mandar a peça ao cliente, **feche a issue**. É o fechamento que conta a entrega em `app/fila.json`, em `app/pedidos.html`, em `app/peca.html` e no fechamento do dia.

Peça pronta não é entrega. Sem fechar a issue, o pedido continua na lista de quem espera você.

## 5. Onde conferir cada coisa

| Arquivo | O que diz |
| --- | --- |
| `app/qualidade.json` | quantas páginas a guarda conferiu, quantas reprovou, quantas estão órfãs |
| `app/malha.json` | quantas páginas e quantos links internos existem |
| `app/manutencao.json` | todas as URLs públicas conferidas, com falhas abertas e resolvidas |
| `app/fila.json` | pedidos, estado de cada um, peça e hora de fechamento |
| `app/espera.json` | só o que depende de uma decisão ou de um ato seu |
| `app/fechamento.json` | números do dia, com a série dos últimos sete dias |

A regra vale para tudo: número na tela sai de um registro, nunca digitado. O que não pode ser medido aparece como não medido, com o motivo.

## 6. O que ainda depende do dono

- **Canal público de contato**: o site não publica e-mail nem WhatsApp. Quem quer a peça consegue montar o pedido, copiar o texto e copiar o link, mas não tem para onde mandar.
- **Valor e envio da proposta**: o sistema não sugere preço e não manda nada para ninguém.

O `app/painel.html` mostra as duas linhas, medidas, na seção "Autonomia".

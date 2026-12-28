# Promo vertical de até 12 s

Gerador de peça promocional vertical (1080x1920) para um negócio, com trilha instrumental
sintetizada localmente, fundo por imagem do lote e logo opcional. Sem serviço pago, sem API,
sem editor.

## Uso

```bash
node promo/build.mjs --nome "Padaria Aurora" --servico "pão quente das 6h às 10h" --cidade "Osasco"
node promo/build.mjs --lote promo/exemplos.json      # vários de uma vez
node promo/build.mjs --lote promo/exemplos.json --forcar   # re-renderiza mesmo se já existir
node promo/build.mjs --lote ... --sem-registrar      # só renderiza, não mexe no videos.json
node promo/build.mjs --lote ... --sem-audio          # peça muda
```

## Campos por negócio

| campo     | obrigatório | o que faz |
|-----------|-------------|-----------|
| `nome`    | sim         | cartão 1, 3,6 s |
| `servico` | sim         | cartão 2, 4,4 s |
| `cidade`  | sim         | linha de apoio do cartão 1 |
| `imagem`  | não         | fundo (jpg/png). Sem ele, o fundo sai liso escuro |
| `logo`    | não         | logo no topo. Sem ele, a peça sai sem logo e sem placeholder |
| `fala`    | não         | frase falada. Primeira sentença no cartão do nome, o resto no cartão do serviço |

## O que a peça tem

- 1080x1920, H.264, 10,6 s (limite 12 s), 30 fps, `+faststart`
- trilha instrumental gerada em Node (`promo/trilha.mjs`): pad Am–F–C–G, arpejo, shaker, fade in/out
- voz local quando há motor (ver abaixo), mixada com a trilha a 42%
- fundo com véu escuro para o texto ficar legível no celular
- três cartões: nome+cidade, serviço, assinatura A3

## Voz

`promo/voz.mjs` tenta, nesta ordem, motores locais (nenhum é serviço pago, nenhum usa API):

1. **piper** — binário e modelo pt_BR (`faber/medium`) baixados na própria execução do runner.
   O workflow grava `PIPER_BIN` e `PIPER_MODEL`.
2. **espeak-ng** — instalado por apt; robótico, mas fala.
3. **nenhum** — a peça sai só com a trilha e o registro grava `voz.entrou: false` com o motivo.
   O lote nunca quebra por causa da voz.

A fala é dividida em sentenças: a primeira toca no cartão do nome (a partir de 0,45 s) e a
segunda no cartão do serviço (a partir de 3,75 s). Se não couber na janela, a engine acelera;
se ainda não couber, a fala fica fora em vez de ser cortada no meio.

Flags: `--sem-voz` (peça sem fala) e `--sem-audio` (peça muda).

## O que a peça não tem

- imagem de terceiro: o fundo é gerado localmente ou vem do lote
- legenda animada, transição elaborada

## Fundos

`promo/fundo.mjs` gera um fundo 1080x1920 por gradiente + brilho radial + grão:

```bash
node promo/fundo.mjs promo/fundos/padaria-aurora.jpg '#7a4a1e' '#1e1108' '#f2b968' 11
```

## Saída

- `app/video/promo-<slug>.mp4` e `.jpg` (poster)
- registro em `app/video/videos.json` com `tipo: "promo-12s"`, `versao_tecnica`, `tem_audio`,
  `tem_imagem`, `tem_logo`, duração, bytes e hash
- URLs: `https://a3ecossistema.github.io/a3-rodadas/app/video/promo-<slug>.mp4`

Repetir a execução não duplica: mesma entrada, mesmo arquivo.

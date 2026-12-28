# promo/

Gerador de promo vertical de até 12 segundos. É a oferta de entrada da A3: um vídeo promocional curto, feito a partir de três informações.

## Comando

```bash
node promo/build.mjs --nome "Padaria Aurora" --servico "pão quente das 6h às 10h" --cidade "Osasco"
node promo/build.mjs --lote promo/exemplos.json
```

Saída: `app/video/promo-<slug>.mp4` (1080x1920, H.264, até 12 s) e um poster `.jpg`.
O registro entra em `app/video/videos.json` com tipo `promo-12s`, hora, tamanho e hash.

## Como a peça é montada

Três cartões, texto grande, fundo escuro:

1. nome do negócio + cidade (3,6 s)
2. serviço oferecido (4,4 s)
3. assinatura A3 (2,6 s)

Total 10,6 s, abaixo do limite de 12 s. Tipografia desenhada linha por linha pelo ffmpeg, sem editor, sem trilha e sem imagem de terceiro.

## Limites

- Não tem áudio, imagem de fundo nem locução: só texto sobre fundo escuro.
- O texto precisa caber: nome até 14 caracteres por linha, serviço até 18. Acima disso o comando quebra em mais linhas, e se passar de 12 s ele falha de propósito em vez de gerar peça longa.
- Nomes em `exemplos.json` são ilustrativos, não clientes.

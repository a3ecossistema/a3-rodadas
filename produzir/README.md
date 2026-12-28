# produzir/

Construtor da etapa 03 (Produzir) do painel das oito etapas.

- `build.mjs` lê o post mais recente do feed público do blog da A3, extrai o texto,
  e renderiza uma peça vertical 1080x1920 com ffmpeg (tipografia em vídeo).
- Saída em `app/video/`: `<slug>.mp4`, `<slug>.jpg` (poster) e `videos.json` (registro com hora, tamanho e hash).
- Roda no GitHub Actions (workflow `Estado das oito etapas`), de hora em hora, antes do estado.
- Idempotente: só produz para post que ainda não tem peça. Uma peça por execução.
- Sem gasto, sem conta nova, sem API paga, sem publicação em rede social.

A peça é tipografia em vídeo a partir do texto do próprio post: sem trilha, sem imagem de terceiro.

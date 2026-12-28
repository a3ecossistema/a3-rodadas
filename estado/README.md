# estado/

Script que monta o `app/estado.json` lido pelo painel das oito etapas.

- `build.mjs` roda no GitHub Actions (workflow `.github/workflows/estado.yml`), de hora em hora.
- Lê o próprio repositório (`git log`), o feed público do Blogger e a API de execuções do Actions.
- Não usa chave, não usa serviço pago, não depende de nenhum agente estar acordado.

Regra de leitura do painel: cada etapa mostra o que foi construído e publicado, com hora e link de prova.
Etapa sem construtor medido aparece como zero e marcada NÃO VERIFICADO.

# A3 — Registro de rodadas

Registro público das rodadas de investigação econômica da A3, com empresas citadas, software, ativo publicado, URL, se abre sem login, se foi indexado e o resultado econômico.

Página: https://a3ecossistema.github.io/a3-rodadas/

Lista curta para colar no ChatGPT: resumo.md

Cada leitura feita depois do checkpoint R156/37 fica em `leituras.jsonl`, uma linha por leitura com horário, título exato, linha (Macro/Análise) e estado (`conteudo`, `vazio`, `repeticao` ou `parcial`). O build calcula os totais do registro a partir desse arquivo.

Antes de publicar alterações, execute `python3 build_registry.py`. O contador de organizações e a lista correspondente em `resumo.md` são gerados da tabela da página. Para conferir sem alterar arquivos, execute `python3 build_registry.py --check`.

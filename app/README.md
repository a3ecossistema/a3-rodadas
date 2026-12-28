# Aplicativo A3 (PWA)

Aplicativo instalável da A3, servido por GitHub Pages neste repositório.

- URL: https://a3ecossistema.github.io/a3-rodadas/app/
- Fonte de dados: `data.json`, gerado a partir do feed público do Blogger da A3.
- Sem conta, sem chave, sem gasto.

## Arquivos

| Arquivo | Para que serve |
|---|---|
| `index.html` | tela do aplicativo: estado, publicações, botões de atualizar, notificar e instalar |
| `manifest.webmanifest` | nome, ícones, cor, modo standalone (é o que torna instalável) |
| `sw.js` | service worker: abre offline, atualiza `data.json` em segundo plano, notifica publicação nova |
| `data.json` | dados que o app mostra (gerado, não editar à mão) |
| `sync-feed.mjs` | gera o `data.json` a partir do feed público do Blogger |
| `icons/` | ícones 192, 512 e 512 maskable |

## Atualizar o conteúdo

```bash
node sync-feed.mjs            # reescreve data.json com os 30 posts mais recentes
node sync-feed.mjs --max 50   # mais posts
```

Depois é só subir o `data.json` novo (commit). O app pega a versão nova sozinho: o service worker
busca `data.json` sem cache e compara o primeiro post com o último visto.

## O que funciona e o que não funciona

- Instalar na tela de início: Android/Chrome e iPhone/Safari (Compartilhar → Adicionar à Tela de Início).
- Abrir sem internet: sim, o app fica em cache na instalação.
- Atualização em segundo plano: no Android/Chrome, via `periodicsync` (o sistema decide a frequência,
  mínimo pedido de 15 min). No iPhone o sistema não oferece `periodicsync`; a atualização acontece
  quando o app é aberto, e a notificação só aparece com o app em uso ou recém-aberto.
- Notificação de publicação nova: local, disparada pelo próprio service worker quando ele detecta
  post novo no `data.json`. Não é push de servidor: sem o app aberto ou o `periodicsync` rodando,
  não há notificação. Push com app fechado exige um servidor de push (VAPID + inscrição salva),
  que não está construído.
- iOS exige instalação na tela de início antes de permitir notificação de web app.

## Limites conhecidos

- O `data.json` é estático: quem atualiza é o `sync-feed.mjs` (manual ou agendado fora daqui).
- Não há backend: nada de aprovar/recusar do painel por aqui.
- O service worker só controla o próprio diretório (`/a3-rodadas/app/`).

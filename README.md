# Pig Bot

Um app de controle de finanças feito com uma integração ao Telegram via Bot para receber comandos personalizados interpretados por uma LLM para salvar dados financeiros.

**[Ver a demonstração do site](https://jorgevvs2.github.io/pigbot/)**, com dados fictícios e sem salvar nada.

O andamento está em [docs/todos.md](docs/todos.md) e o contexto, em [docs/briefing.md](docs/briefing.md).

## O bot em ação

Conte o gasto por texto ou por voz, confira o que o bot entendeu e toque em **Confirmar**. Nada é salvo antes disso.

| Por texto | No cartão, com o vencimento da fatura |
| :---: | :---: |
| <img src="docs/gifs/bot-texto.gif" width="320" alt="A mensagem &quot;Banana 20 reais pix&quot; vira um gasto de R$ 20,00 em Mercado, salvo depois de tocar em Confirmar"> | <img src="docs/gifs/bot-cartao.gif" width="320" alt="A mensagem &quot;Mercado 359,90 itau&quot; vira uma compra no cartão Itaú, com a data da compra e a do vencimento da fatura"> |
| **Por voz** | **Se faltar o pagamento, ele pergunta** |
| <img src="docs/gifs/bot-voz.gif" width="320" alt="O bot transcreve um áudio sobre uma compra de remédio de 400 reais no Pix e salva o gasto em Saúde depois da confirmação"> | <img src="docs/gifs/bot-pergunta.gif" width="320" alt="O bot ouve &quot;Gastei 10 reais no mercado&quot;, pergunta como foi pago e, ao tocar em Cancelar, não salva nada"> |

As esperas pela resposta foram aceleradas em algumas gravações.

## Rodar com Docker

Só é preciso ter o [Docker](https://docs.docker.com/get-docker/) com Docker Compose.

```sh
cp .env.example .env
docker compose up -d --build
docker compose exec app python -m app.cli user nome --name "Nome no site"
```

O último comando pede a senha e cria o usuário. Rode uma vez para cada pessoa. Para trocar uma senha, rode de novo com o mesmo usuário.

Depois, abra <http://localhost:8000>.

As migrações do banco rodam sozinhas quando o contêiner inicia.

### No servidor

- Troque `POSTGRES_PASSWORD` no `.env` antes da primeira execução, usando só letras e números.
- Para abrir em outros aparelhos da rede, defina `APP_BIND=0.0.0.0`.
- O site usa HTTP. Não o exponha na internet sem um proxy com HTTPS e `SESSION_COOKIE_SECURE=true`.

### Publicar no domínio com o Cloudflare Tunnel

1. No painel do Cloudflare, crie um túnel e adicione um endereço público (*public hostname*) com o serviço `http://app:8000`.
2. No `.env`, preencha `TUNNEL_TOKEN` e defina `COMPOSE_PROFILES=tunnel` (ou `tunnel,bot`, se usar o bot) e `SESSION_COOKIE_SECURE=true`.
3. Rode `docker compose up -d`.

Antes de publicar, troque as senhas fracas: qualquer pessoa na internet poderá abrir a tela de login. Para tirar o site do ar, rode `docker compose stop cloudflared`.

### Placa de vídeo

O LLM e a transcrição de voz rodam em uma placa NVIDIA ([0006](docs/decisions/0006-placa-de-video.md)). No Windows, basta ter o driver da NVIDIA e o Docker Desktop com WSL 2. Sem a placa, os serviços `bot` e `ollama` não iniciam: remova o bloco `deploy` dos dois no `docker-compose.yml` e defina `WHISPER_DEVICE=cpu`.

Para conferir, envie uma mensagem ao bot e rode `docker compose exec ollama ollama ps`. A coluna `PROCESSOR` deve mostrar `100% GPU`. Se outro programa, como um jogo, ocupar a memória da placa, o LLM pode ficar mais lento e a transcrição pode falhar.

### Modo de descanso

Depois de 5 minutos sem uso, o LLM e o modelo de voz saem da memória da placa. A próxima mensagem os carrega de novo e demora alguns segundos a mais. O bot, o site e o banco continuam no ar. Para mudar o tempo, defina `IDLE_MINUTES` no `.env` e rode `docker compose up -d`.

### Bot do Telegram

1. Crie o bot com o [@BotFather](https://t.me/BotFather) e preencha `TELEGRAM_BOT_TOKEN` no `.env`.
2. Inclua `bot` em `COMPOSE_PROFILES`. Se já usa o túnel, fica `COMPOSE_PROFILES=tunnel,bot`.
3. Rode `docker compose up -d --build`.
4. Cada pessoa envia uma mensagem ao bot. Ele não responde, mas o id dela aparece em `docker compose logs bot`.
5. Copie os ids para `TELEGRAM_ALLOWED_USER_IDS`, separados por vírgula, e rode `docker compose up -d` de novo.

#### Registrar um gasto

1. No site, em **Cartões**, cadastre o fechamento e o vencimento de cada cartão. Só é preciso fazer isso uma vez.
2. Envie uma mensagem, como "mercado 50 no pix" ou "tênis 300 em 3x no nubank ontem".
3. Confira o que o bot entendeu e toque em **Confirmar**. Se faltar a categoria ou o pagamento, ele pergunta antes.

Também dá para mandar até 8 gastos de uma vez, como "gasolina 120, pedágio 14 e lanche 30 no débito". O bot mostra uma lista e salva todos com um toque.

- **Pagamento e data citados uma vez** valem para todos se estiverem no começo ou no fim da mensagem. No meio, valem só para aquele gasto.
- **Editar** também remove um gasto da lista.
- O que não foi entendido vem em um aviso separado. Se o bot não conseguir separar os valores com segurança, ele recusa a mensagem toda.

- **Editar** troca a categoria ou o pagamento. Para corrigir valor, data ou descrição, cancele e envie de novo.
- **Cartão:** a compra sai do dinheiro do mês em que foi feita, e não do mês da fatura. Compra no dia do fechamento vai para a fatura seguinte. O bot mostra as duas datas, a da compra e a em que a fatura vence. No parcelado, cada parcela conta em um mês.
- **Pago ou pendente:** Pix, débito, dinheiro, transferência e Alelo entram como pagos. Cartão, boleto e "Outro" entram como pendentes, e o pagamento é confirmado no site.
- Um gasto sem resposta não entra em nenhuma conta e é apagado depois de 30 dias.

O bot só atende conversas privadas de quem está na lista. Não o rode em duas máquinas ao mesmo tempo: o Telegram aceita um só processo por token.

### Interpretação de gastos com LLM

O bot usa um modelo local do [Ollama](https://ollama.com). As mensagens não saem da sua rede.

1. No `.env`, inclua `llm` em `COMPOSE_PROFILES` e preencha `LLM_MODEL`, por exemplo `qwen3.5:4b`.
2. Rode `docker compose up -d --build`.
3. Baixe o modelo: `docker compose exec ollama ollama pull qwen3.5:4b`.

O LLM só identifica o tipo de mensagem, a descrição, a categoria, o valor e a pessoa. Datas, parcelas e contas são lidas e calculadas pela aplicação, que recusa um valor que não esteja na mensagem.

Para comparar modelos, baixe cada um e rode (com `--cpu`, sem a placa de vídeo):

```sh
docker compose exec bot python -m app.parsing.benchmark --model qwen3.5:4b
```

Para usar mensagens suas, crie `parsing-cases.local.json` no formato de `app/parsing/cases.json`, copie-o com `docker compose cp parsing-cases.local.json bot:/tmp/cases.json` e acrescente `--cases /tmp/cases.json`. O arquivo está no `.gitignore`.

### Mensagens de voz

O bot transcreve o áudio nesta máquina, mostra o que ouviu e segue como em uma mensagem de texto. O áudio não é salvo.

1. No `.env`, preencha `WHISPER_MODEL` com `base`, `small` ou `large-v3-turbo`. O escolhido foi o `large-v3-turbo` ([0005](docs/decisions/0005-mensagens-de-voz.md)). Modelos maiores erram menos, mas são mais lentos e usam mais memória.
2. Rode `docker compose up -d --build`. O modelo é baixado quando o bot inicia, e o log avisa quando a transcrição está pronta.

Se o log mostrar erro 429, o Hugging Face limitou os downloads da sua conexão. Tente mais tarde ou crie um token de leitura gratuito no site deles e preencha `HF_TOKEN`.

Cada áudio pode ter até 60 segundos. Confira o valor antes de confirmar: "sessenta" e "setenta" soam parecido.

Para comparar modelos com áudios seus, crie a pasta `voice-cases.local`, que está no `.gitignore`, com os arquivos e um `cases.json` assim:

```json
[{"file": "1.ogg", "said": "tênis trezentos em três vezes no nubank", "amounts": ["300"], "installments": [3], "payment_method": ["Nubank"]}]
```

```sh
docker compose run --rm --no-deps -v ./voice-cases.local:/cases:ro bot python -m app.voice.benchmark --model small --cases /cases
```

### Comprovantes de Pix

Com o LLM ligado, o bot também lê a foto de um comprovante de Pix enviado. Não precisa de outra configuração, mas o modelo tem de aceitar imagens, como o `qwen3.5:4b`. A imagem não é salva.

- Escreva na legenda o que foi, como "almoço". Sem legenda, o bot pergunta a categoria.
- Envie como foto, não como arquivo. PDF, Pix recebido e Pix agendado são recusados.
- O mesmo comprovante não é salvo duas vezes. Se você apagar o gasto no site, pode enviá-lo de novo.

Confira o valor e quem recebeu antes de confirmar ([0007](docs/decisions/0007-comprovantes-de-pix.md)).

Para medir a leitura com comprovantes seus, crie uma pasta fora do repositório com as imagens e um `expected.json`:

```json
[{"file": "a.jpg", "caption": "almoço", "amount": "47.90", "date": "2026-12-30"}, {"file": "b.jpg", "error": "received"}]
```

```sh
docker compose run --rm --no-deps -v D:/comprovantes:/receipts:ro bot python -m app.parsing.receipt_benchmark --model qwen3.5:4b --folder /receipts
```

### Importar a planilha

A importação só funciona com o banco vazio. Ela compara os totais de cada mês com os da planilha e não grava nada se algum for diferente.

```sh
docker compose cp Planner_Financeiro_2027.xlsx app:/tmp/planner.xlsx
docker compose exec app python -m app.cli import-planner /tmp/planner.xlsx
```

Para só conferir, sem gravar, acrescente `--dry-run`.

### Exportar e importar em JSON

No menu **Mais**, no topo da página, **Exportar** baixa todos os dados financeiros em um arquivo JSON, no mesmo formato do Samyllab (`samyllab-finance-v1`). **Importar** aceita arquivos dos dois sites e mostra um resumo antes de gravar:

- **Adicionar e atualizar**: atualiza os lançamentos com o mesmo id, cria os novos e mantém o resto.
- **Substituir tudo**: deixa só o que está no arquivo e, antes, baixa um backup dos dados atuais.

Um arquivo com qualquer registro inválido é recusado por inteiro. Os cartões, as faturas pagas e o dia de cada confirmação também entram no arquivo; usuários e senhas, não. Um arquivo antigo, sem cartões, deixa os cartões do site como estão, mesmo em **Substituir tudo**.

### Páginas do site

São cinco, no menu do topo; no celular, na barra de baixo. Trocar de página mantém o mês escolhido.

- **Início**: o dinheiro que temos agora, para onde ele foi, os cartões e as contas do mês. Um gasto pode ser lançado ali mesmo.
- **Movimentações**: tudo o que entrou e saiu, em calendário ou lista, com busca e filtros.
- **Cartões**: a fatura de cada um, as parcelas que ainda vêm e o que outras pessoas têm para devolver. Os cartões são cadastrados aqui.
- **Metas**: quanto já foi guardado, em que conta está e de onde veio.
- **Ano**: o resumo do ano, mês a mês, e a previsão dos próximos meses.

**Dinheiro que temos** é a sobra do mês anterior, mais o que já entrou, menos o que foi guardado e gasto ([0008](docs/decisions/0008-redesign-e-regras-de-dinheiro.md)). O vale-alimentação e as compras para outras pessoas ficam fora dessa conta.

O site respeita a opção de reduzir movimento do aparelho.

### Backup do banco

```sh
docker compose exec -T db sh -c 'pg_dump -U "$POSTGRES_USER" "$POSTGRES_DB"' > backup.sql
```

## Desenvolvimento

Além do Docker, instale o [uv](https://docs.astral.sh/uv/getting-started/installation/) e o Node.js 24.

```sh
docker compose up -d db
uv sync
uv run alembic upgrade head
uv run uvicorn app.main:app --reload
```

Para rodar o bot, use `uv run python -m app.bot`. Ele precisa do banco com as migrações aplicadas, mas não da API.

Em outro terminal, inicie o site em <http://localhost:5173>:

```sh
cd frontend
npm install
npm run dev
```

Se a porta 8000 estiver ocupada pelo contêiner, pare-o com `docker compose stop app`.

### Testes e lint

```sh
uv run pytest
uv run ruff check .
uv run ruff format --check .
cd frontend && npm test && npm run build
```

Os testes da API precisam do banco no ar. Eles usam um banco separado, com o sufixo `_test`, criado e apagado a cada execução.

O GitHub Actions roda essas checagens em cada PR, procura segredos e arquivos proibidos no histórico e monta a imagem Docker quando as dependências mudam. O merge na `main` só é liberado quando tudo passa.

### Demonstração

A cada mudança na `main`, o GitHub Actions publica a demonstração no GitHub Pages. Os dados são inventados e ficam em `tools/demo_data.py`: a API real calcula os totais em um banco temporário, e as respostas são gravadas em um arquivo. Para ver no seu computador:

```sh
cd frontend && npm run build:demo && cd ..
uv run python -m tools.demo frontend/dist-demo/demo.json
uv run python -m http.server 8080 --directory frontend/dist-demo
```

## Estrutura

| Caminho | Conteúdo |
| --- | --- |
| `app/domain/` | Regras: categorias, parcelas e totais do mês |
| `app/persistence/` | Modelos e acesso ao banco |
| `app/web/` | API e login |
| `app/importer.py` | Importação da planilha |
| `app/backup.py` | Exportação e importação em JSON |
| `app/cli.py` | Comandos de usuário e importação |
| `app/bot/` | Bot do Telegram |
| `app/voice/` | Transcrição das mensagens de voz |
| `app/parsing/` | Interpretação de gastos e comprovantes com o LLM |
| `frontend/` | SPA em React, Vite e TypeScript |
| `tools/` | Gerador dos dados da demonstração |
| `migrations/` | Migrações do Alembic |

## Direitos

Este repositório é público, mas a arte dele não é livre. O porquinho, a logo e as ilustrações são de Sâmylla Mariano da Silva, com todos os direitos reservados. Nenhuma licença de código se aplica a eles: não copie, não altere e não use em outro projeto sem autorização. Eles estão em `frontend/src/assets/` (pastas `cartoes/`, `estampa/`, `logo/` e `pigbot/`) e em `frontend/public/icon.svg`.

Os ícones de interface, em `frontend/src/assets/icones/`, são Material Symbols Rounded, do Google (licença Apache 2.0). As fontes Figtree, Boldonse e Bitcount Prop Single estão no Google Fonts.

## Decisões

As decisões ficam em [docs/decisions/](docs/decisions/) e o desenho desta versão, em [docs/superpowers/specs/](docs/superpowers/specs/).

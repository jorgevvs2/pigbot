# Tarefas

## Decisões em aberto

Nenhuma no momento.

## Decisões tomadas

Registradas em [0002](decisions/0002-llm-hospedagem-dominio-e-site.md):

- [x] Onde o LLM roda: modelo local com Ollama
- [x] Hospedagem: servidor próprio, em Docker (o Alpine Linux foi trocado pela [0006](decisions/0006-placa-de-video.md))
- [x] Categorias: as da planilha de referência (trocadas pelas do design na [0008](decisions/0008-redesign-e-regras-de-dinheiro.md))
- [x] Parcelamento: um lançamento com N parcelas, cada uma contada no seu mês
- [x] Site: SPA, em React, Vite e TypeScript
- [x] Primeira versão: site e backend para aposentar a planilha; Telegram depois

Registrada em [0003](decisions/0003-telegram-long-polling.md):

- [x] Conexão com o Telegram: long polling

Registradas em [0004](decisions/0004-modelo-do-llm-e-faturas.md):

- [x] Modelo do Ollama: `qwen3.5:4b`
- [x] Compra no cartão: cadastrar fechamento e vencimento de cada cartão

Registrada em [0005](decisions/0005-mensagens-de-voz.md):

- [x] Modelo de transcrição de áudio: `large-v3-turbo`

Registrada em [0006](decisions/0006-placa-de-video.md):

- [x] Servidor: este PC, com Windows, Docker Desktop e uma RTX 4060
- [x] LLM e transcrição de áudio na placa de vídeo
- [x] Modo de descanso: modelos fora da memória após 5 minutos sem uso

Registrada em [0007](decisions/0007-comprovantes-de-pix.md):

- [x] Comprovantes de Pix: lidos pelo mesmo modelo, em duas leituras

Registradas em [0008](decisions/0008-redesign-e-regras-de-dinheiro.md):

- [x] Redesign: uma regra só para todos os meses, categorias do design e telas 19 a 43 aprovadas

## Fase 0: Fundação

- [x] Estrutura do repositório e documentação inicial
- [x] Dependências, lint e testes configurados
- [x] Configuração por variáveis de ambiente
- [x] Rota `GET /health`
- [x] PostgreSQL no Docker Compose
- [x] Alembic inicializado, sem migrações

## Fase 1: Site e backend

- [x] Lançamentos, parcelas, fixos, receitas, aportes e terceiros
- [x] Confirmação por mês, idempotente
- [x] Saldo do Alelo, limites por categoria e metas
- [x] Resumo do mês e do ano
- [x] Login com usuário e senha
- [x] Importação da planilha com conferência dos totais
- [x] Contêiner único com API e site
- [x] Exportação e importação dos dados em JSON, no formato do Samyllab
- [x] Demonstração do site no GitHub Pages, com dados fictícios
- [x] Data do lançamento, separada do vencimento, com ordenação por ela
- [x] Seções do Samyllab: calendário, cartões, reembolsos, metas livres, investimentos e gráficos do ano

## Fase 2: Servidor

- [x] Implantação em Docker no PC com placa de vídeo
- [x] Conferir se a memória comporta o LLM e o `large-v3-turbo` juntos (cerca de 6 de 8 GB da placa)
- [ ] Repetir a comparação de voz na placa de vídeo com gravações reais
- [ ] Backup automático e teste de restauração
- [ ] HTTPS, se o site for acessado de fora de casa
- [x] Mínimo de 8 caracteres na senha (`MIN_PASSWORD_LENGTH`)
- [ ] Trocar as senhas criadas antes do mínimo de 8 caracteres
- [ ] Limite de tentativas de login
- [x] Integração contínua com testes e lint

## Fase 3: Bot do Telegram

- [x] Allowlist por id do Telegram
- [x] Resposta simples a mensagens de texto

## Fase 4: Interpretação com LLM

- [x] Schema Pydantic da saída do LLM
- [x] Cliente do Ollama
- [x] Comparação de modelos com mensagens inventadas (`app/parsing/benchmark.py`)
- [ ] Comparação no servidor, com mensagens reais em português
- [x] Tratamento de respostas inválidas ou ambíguas

## Fase 5: Confirmação pelo Telegram

- [x] Cadastro de fechamento e vencimento dos cartões
- [x] Botões Confirmar, Editar e Cancelar
- [x] Persistência idempotente pelo `update_id` do Telegram
- [x] Testes de idempotência

## Fase 6: Mensagens de voz

- [x] Números por extenso, em texto e em áudio
- [x] Transcrição local com `faster-whisper`
- [x] Mensagens de voz no bot
- [x] Comparação com áudios reais e escolha do modelo

## Fase 7: Vários gastos em uma mensagem

- [x] Separação pelo LLM, conferida pela aplicação
- [x] Lista única, com confirmação, edição e remoção
- [x] Comparação com o modelo real, sem placa de vídeo
- [ ] Teste no Telegram, por texto e por voz

## Fase 8: Comprovantes de Pix

- [x] Leitura da foto em duas etapas, conferida pela aplicação
- [x] Bloqueio de comprovante repetido pelo ID da transação
- [x] Fotos no bot
- [x] Medição com 8 comprovantes reais
- [ ] Conferir os valores lidos com os comprovantes
- [ ] Testar um Pix recebido e um agendado reais
- [ ] Teste no Telegram, com a transcrição de voz carregada

## Fase 9: Redesign

Passo a passo no [plano](superpowers/plans/2027-01-01-redesign-do-site.md).

- [x] 1. Base, decisão e cópia de segurança
- [x] 2. Categorias do design
- [x] 3. Quando a compra conta e o dinheiro que temos
- [x] 4. Cartões cadastráveis e faturas
- [x] 5. Metas com origem, conta e valor por mês
- [x] 6. API do mês
- [x] 7. API do ano
- [x] 8. Demonstração com os números das telas
- [x] 9. Cores, fontes, arte e casca
- [x] 10. Peças de formulário e painéis
- [x] 11. Porquinho
- [x] 12. Cartão 3D e pilha
- [x] 13. Início
- [x] 14. Novo lançamento e edição
- [x] 15. Limites e contas do mês
- [x] 16. Movimentações
- [x] 17. Cartões
- [x] 18. Metas
- [x] 19. Ano
- [x] 20. Login, vazios, erro e menu Mais
- [x] 21. Movimentos
- [ ] 22. Limpeza, revisão e entrada em uso (falta a entrada em uso)

Entrada em uso:

- [x] Confirmar com a Sâmylla que a arte pode ficar pública, antes de enviar a branch
- [ ] Exportar o JSON, rodar `pg_dump` e testar as migrações em uma cópia do banco, comparando os totais
- [ ] Parar o bot, aplicar as migrações no banco de uso e conferir "Dinheiro que temos" com o saldo real
- [ ] Testar o site com um leitor de tela

Pendências:

- [ ] O bot reconhecer os cartões criados no site (hoje, só Itaú, Mercado Pago e Nubank)

## Fase 10: Início novo e avisos

Regras na [decisão 0009](decisions/0009-inicio-novo-e-avisos.md).

- [x] API dos avisos
- [x] Sino e painel Avisos em todas as páginas
- [x] Cartões em pilha ao lado do gráfico
- [x] Gráfico em duas vistas
- [x] Balão do Pigbot

## Depois

- [ ] Importar a aba Investimentos da planilha (está vazia; no site, os investimentos já existem)

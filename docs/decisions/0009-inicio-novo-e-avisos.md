# 0009: Início novo e avisos

- Status: aceita
- Data: 2027-01-02
- Complementa a [0008](0008-redesign-e-regras-de-dinheiro.md).

## Contexto

A Sâmylla redesenhou o Início para deixar a tela mais limpa. No computador, os cartões passam a uma pilha ao lado do gráfico, e os dois gráficos dividem o mesmo lugar. A seção "O Pigbot reparou" sai da página: as frases vão para um balão ao lado do Pigbot e para um painel de avisos, aberto por um sino em todas as páginas.

## Decisão

1. **Antecedência:** uma conta a vencer entra em "Precisa de vocês", e no número do sino, a partir de **5 dias** antes. As atrasadas entram sempre.
2. **"4 contas a pagar"** continua no Início, embora o Figma não mostre o link.
3. **"+ Novo lançamento"** some só no Início, que já tem o lançamento rápido. Parcelado, fixo, dinheiro extra e outra data são lançados a partir das outras páginas. O Início vazio mantém o botão.

### Pontos que o desenho não resolve

| Ponto | Adotado |
|---|---|
| Período de "O que mudou" | Mês atual, do mais novo para o mais antigo: faturas pagas, dinheiro guardado e salários que caíram. Fatura paga sem data conhecida não aparece |
| Mês de cada um | O painel fala sempre de hoje. O balão fala do mês que está na tela |
| Número do sino | Conta só "Precisa de vocês" e baixa quando a conta é paga. Não há "marcar como lido" |
| Conta do começo do mês seguinte | Entra se vencer em até 5 dias |
| Nada a mostrar | Grupo vazio some. Com tudo vazio, "Nenhum aviso por enquanto." |
| Mais ou menos de 4 cartões | A altura da pilha acompanha a quantidade |
| Texto da conta atrasada | "Energia venceu no dia 10", e não "A conta de energia venceu", porque o nome da conta é livre |
| Celular | Cartões, tipos de gasto e categorias continuam um embaixo do outro, sem setas |

## Consequências

- Os avisos têm rota própria, `GET /api/notices`, e as regras ficam em `app/domain/notices.py`.
- O balão não é lido sozinho por leitores de tela, para não interromper a cada frase. As mesmas frases estão no painel.

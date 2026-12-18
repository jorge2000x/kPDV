# 04 — Models Qt para QML

**Objetivo:** `ProdutosModel`, `MesasModel` e `CarrinhoModel` (`QAbstractListModel`) reativos e rápidos.
**Depende de:** 02, 03 · **Fase:** 2 · **Estado:** stubs criados em `src/models/`.

## Padrão comum
- Roles definidos em `roleNames()` com nomes em camelCase para o QML (`produtoId`, `nome`, `precoCentavos`, `precoTexto`).
- O model guarda uma lista de `dict`/`dataclass` em memória; `refresh()` recarrega do repositório e usa `beginResetModel/endResetModel`. Mudanças pontuais usam `beginInsertRows`/`dataChanged`.
- Formatação de moeda: expor `precoTexto` já formatado por `formatar_brl` (QML não formata dinheiro).
- Nenhum SQL no model: chama funções de `repos/` e de `domain/`.

## ProdutosModel
1. Propriedades QML: `busca` (str), `categoriaId` (int, 0 = todas), `count`.
2. Ao mudar `busca`/`categoriaId`, **debounce de 150 ms** (`QTimer` single-shot) e consulta `produtos.buscar(...)` no banco — não filtre em memória.
3. Roles: `produtoId, nome, codigoInterno, precoCentavos, precoTexto, categoriaId, unidade`.
4. Slot `Q_INVOKABLE produtoPorCodigo(codigo)` para leitor de código de barras (Enter no campo de busca adiciona direto se houver match exato).

## MesasModel
1. Roles: `mesaId, numero, identificacao, status, totalCentavos, totalTexto, abertaDesde, itens`.
2. `refresh()` com uma query agregada (mesas LEFT JOIN pedidos abertos + soma de itens) — não uma query por mesa.
3. `status`: `livre | ocupada | fechamento`; QML mapeia para cores (`Kirigami.Theme.positiveBackgroundColor`, etc.).
4. Atualização periódica leve (QTimer 30 s) só para o tempo decorrido; mudanças de status vêm por sinal do `PdvController`.

## CarrinhoModel
1. Estado da venda atual: lista de itens `{produtoId, nome, qtd, precoUnitCentavos, descontoCentavos, observacao, adicionais[], enviadoCozinha}`.
2. Slots: `adicionar(produtoId, qtd=1)`, `remover(row)`, `alterarQuantidade(row, qtd)`, `aplicarDescontoItem(row, centavos)`, `definirObservacao(row, texto)`, `adicionarAdicional(row, adicionalId)`, `limpar()`, `carregarPedido(pedidoId)`.
3. Properties notificáveis: `subtotalCentavos`, `descontoCentavos`, `taxaServicoCentavos`, `totalCentavos` (+ versões `...Texto`). Calculadas por `src/domain/totais.py` (plano 05) a cada mudança — o model não faz conta.
4. Itens já enviados à cozinha: edição de quantidade/remoção exige motivo e vira `cancelado_em` (não apaga), e gera reimpressão de cancelamento na cozinha.
5. Persistência: cada alteração grava o pedido (rascunho no SQLite) — queda de energia não perde a comanda.

## Critérios de aceite
- Lista de 2.000 produtos rola a 60 fps (`ListView` com `reuseItems: true`, delegates leves).
- Alterar quantidade atualiza os totais sem recarregar a lista inteira.
- Testes: lógica de totais coberta em `domain`; para os models, teste com `QCoreApplication` e `QAbstractItemModelTester` (`PySide6.QtTest`) rodando local (opcional no CI).

## Riscos
- `float` vindo do QML (`SpinBox`) em quantidade: converter com `Decimal(str(x))`.
- Model acessado de worker thread: proibido — workers emitem sinais para a thread da UI.

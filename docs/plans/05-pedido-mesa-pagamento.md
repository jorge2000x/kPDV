# 05 — Pedido, mesa e pagamento

**Objetivo:** fluxo completo *abrir mesa → lançar itens → enviar à cozinha → fechar comanda* com desconto, taxa de serviço, pagamento dividido e troco.
**Depende de:** 03, 04 · **Fase:** 2 · **Estado:** `PdvController` é stub.

## Arquivos
`src/domain/totais.py`, `src/domain/pagamento.py`, `src/db/repos/pedidos.py`, `src/db/repos/mesas.py`, `src/controllers/pdv_controller.py`, `tests/test_carrinho.py` (remover o skip), `tests/test_pagamento.py`, `tests/test_pedidos_repo.py`.

## 1. Cálculo de totais — `domain/totais.py` (puro)
```python
@dataclass(frozen=True)
class ItemCalc: qtd: Decimal; preco_unit: int; desconto: int; adicionais: tuple[int, ...]
@dataclass(frozen=True)
class Totais: subtotal: int; desconto: int; taxa_servico: int; total: int

def total_item(item) -> int          # (preco_unit + sum(adicionais)) × qtd − desconto, ≥ 0
def calcular(itens, desconto_total=0, taxa_servico_pct=None) -> Totais
def ratear_desconto(itens, desconto_total) -> list[int]   # proporcional, soma exata
```
- Ordem: `subtotal = Σ total_item` → `− desconto_total` → taxa de serviço sobre `(subtotal − desconto_total)` → `total`.
- **Rateio do desconto** (necessário porque a NFC-e leva `vDesc` por item): proporcional ao valor do item; o resto de centavos vai ao último item para que a soma seja exatamente o desconto.
- Taxa de serviço é removível (cliente pode recusar): `taxa_servico_pct=None|0`.
- Regras: desconto ≤ subtotal; nenhum item negativo; total ≥ 0.

## 2. Pagamento — `domain/pagamento.py` (puro)
```python
TPAG = {"dinheiro": "01", "credito": "03", "debito": "04", "pix": "17", "vr": "10"}
@dataclass class Pagamento: forma: str; valor: int; bandeira=None; autorizacao=None
def validar(pagamentos, total) -> ResultadoPagamento   # restante, troco, erros
```
- `restante = total − Σ valor` (≥ 0 até quitar); `troco` só existe se houver **dinheiro** e `Σ valor > total`; troco ≤ valor pago em dinheiro (não se dá troco de cartão/Pix).
- Cartão/Pix: valor exato do que foi passado; não pode exceder o restante.
- Pagamento dividido: lista de N pagamentos; último dinheiro pode gerar troco.
- Dividir a conta igualmente (opcional): `dividir_igualmente(total, n)` → centavos que somam o total (sobras nas primeiras parcelas).

## 3. Repositório de pedidos
- `abrir_pedido(conn, tipo, mesa_id, turno_id) -> id` (exige turno aberto — plano 06; mesa passa a `ocupada` na mesma transação).
- `obter_pedido_aberto_da_mesa(conn, mesa_id)`; uma mesa tem no máximo 1 pedido `aberto` (índice único parcial na migração 003: `CREATE UNIQUE INDEX ux_pedido_aberto_mesa ON pedidos(mesa_id) WHERE status='aberto' AND mesa_id IS NOT NULL`).
- `adicionar_item`, `atualizar_item`, `cancelar_item(motivo)`, `definir_cliente_doc`, `recalcular(pedido_id)` (grava `subtotal/desconto/acrescimo/total`).
- `listar_itens_nao_impressos(pedido_id)` → por setor, via `categorias.setor_impressao`.
- `fechar_pedido(conn, pedido_id, pagamentos)`: **uma transação**: valida, grava `pagamentos`, `status='fechado'`, `fechado_em`, mesa → `livre`. A emissão fiscal vem **depois** (plano 08) para que falha de SEFAZ nunca impeça cobrar o cliente.
- `cancelar_pedido(pedido_id, motivo)` apenas sem nota autorizada (com nota, o caminho é cancelar a NFC-e — plano 09), exige papel `admin`/`caixa`.

## 4. `PdvController` (QML-facing)
Slots: `abrirMesa(mesaId)`, `novaVendaBalcao()`, `carregarPedido(id)`, `enviarParaCozinha()`, `irParaFechamento()`, `definirDesconto(centavos)`, `alternarTaxaServico(bool)`, `adicionarPagamento(forma, centavos, bandeira, aut)`, `removerPagamento(i)`, `definirCpf(texto)`, `fecharEEmitir()`.
Sinais: `pedidoAlterado`, `erro(mensagem)`, `notaEmitida(pedidoId)`, `pagamentoInsuficiente(restante)`.
- `enviarParaCozinha()`: grava itens, marca `impresso_cozinha=1` **somente após** enfileirar em `fila_impressao` (mesma transação); a impressão em si é assíncrona (plano 07).
- `fecharEEmitir()`: (1) valida pagamentos → (2) `fechar_pedido` → (3) dispara `EmitirNfceWorker` (plano 08) → (4) recibo/DANFE via fila. Passos 1–2 síncronos e rápidos.

## Critérios de aceite
- Soma de itens − desconto + taxa = total, **sempre**, em centavos exatos (teste com 1.000 combinações aleatórias, seed fixa).
- Pagamento dividido Pix + crédito + dinheiro com troco aceito; cartão acima do restante recusado.
- Fechar comanda deixa mesa `livre` e pedido `fechado` atomicamente; queda no meio não deixa estado híbrido (teste forçando exceção entre os passos).
- Mesa com pedido aberto não aceita segundo pedido.

## Riscos
- Taxa de serviço na NFC-e entra como `vOutro` (outras despesas acessórias) — o total fiscal deve fechar com o total do pedido (verificado no plano 08).
- Desconto "no total" × "no item": decidir regra única de rateio e documentar para o contador.

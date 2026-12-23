# 06 — Caixa: turno, sangria, suprimento e fechamento

**Objetivo:** controlar o dinheiro físico por turno, com conferência no fechamento.
**Depende de:** 02 (e 12 para usuários) · **Fase:** 2 · **Estado:** `CaixaController` é stub.

## Arquivos
`src/domain/caixa.py`, `src/db/repos/caixa.py`, `src/controllers/caixa_controller.py`, `src/qml/CaixaPage.qml`, `tests/test_caixa.py`.

## Regras
- Só **um turno `aberto`** por vez (índice único parcial na migração 003: `CREATE UNIQUE INDEX ux_turno_aberto ON caixa_turnos(status) WHERE status='aberto'`).
- Não se abre pedido sem turno aberto; não se fecha turno com pedidos `aberto` (listar quais impedem).
- Sangria não pode exceder o dinheiro esperado em caixa; exige motivo.

## Passos
1. **Abertura:** `abrir_turno(usuario_id, valor_inicial)` → grava `caixa_turnos`. Valor inicial = fundo de troco.
2. **Movimentos:** `registrar_suprimento(turno, valor, motivo)` / `registrar_sangria(...)` → `caixa_movimentos`; imprimir comprovante pequeno (fila, plano 07).
3. **Resumo do turno** (`domain/caixa.py`, função pura `resumir(...)`), tudo em centavos:
   - vendas por forma (`pagamentos` de pedidos do turno, **menos troco** na forma dinheiro);
   - `dinheiro_esperado = valor_inicial + vendas_dinheiro(líquidas de troco) + suprimentos − sangrias`;
   - totais de cartão/Pix para conferência com a maquininha;
   - descontos e taxas de serviço do turno; qtde de notas emitidas/em contingência/canceladas.
4. **Fechamento:** operador informa dinheiro contado → `diferenca = contado − esperado` (positiva = sobra, negativa = falta). Gravar `valor_fechamento_informado_centavos`, `usuario_fechamento_id`, `fechado_em`, `status='fechado'`. Mostrar diferença antes de confirmar (`Kirigami.InlineMessage`); diferença ≠ 0 exige justificativa (campo novo `observacao_fechamento` via migração 003).
5. **Relatório de fechamento** impresso (resumo acima) e disparo do backup do plano 13.
6. **Cancelamentos:** pedidos cancelados e NFC-e canceladas do turno aparecem no relatório (auditoria).

## Critérios de aceite
- Turno com R$ 100 inicial, R$ 300 em dinheiro (com R$ 20 de troco dados), R$ 50 de sangria → esperado = 100 + 280 − 50 = **R$ 330,00**.
- Segundo `abrir_turno` com turno aberto falha com mensagem clara.
- Fechar turno com mesa aberta é bloqueado listando as mesas.

## Testes
`resumir()` com tabelas de cenário (puro); repositório com banco temporário; teste do índice único de turno aberto.

## Riscos
- Troco: lembre de descontar do dinheiro (`pagamentos.troco_centavos`) — erro clássico que cria "sobra" falsa.
- Pedidos de turno anterior fechados no turno atual: o vínculo é pelo `turno_id` do **pedido**, e o pagamento é contado no turno do fechamento do pedido (definir e documentar; recomendado: turno em que o pagamento foi registrado).

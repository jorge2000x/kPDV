# 07 — Impressão térmica ESC/POS e fila persistente

**Objetivo:** imprimir comandas (cozinha/bar), recibos e DANFE NFC-e em 80 mm sem nunca perder um pedido.
**Depende de:** 05 · **Fase:** 3 · **Estado:** `printer_service.py` é stub; tabela `fila_impressao` existe.

## Arquivos
`src/services/printer_service.py`, `src/services/escpos_layout.py` (novo), `src/db/repos/fila_impressao.py`, `src/services/impressao_worker.py` (novo), `tests/test_escpos_layout.py`, `tests/test_fila_impressao.py`.

## Arquitetura
```
controller → monta bytes ESC/POS (escpos_layout) → INSERT fila_impressao (pendente)
                                                         ↓
                              ImpressaoWorker (QThreadPool, 1 por destino) lê pendentes
                                                         ↓
                          Transporte (USB | TCP:9100 | Serial) → status impresso/erro
```
Gerar os **bytes** no momento do pedido (e não só enfileirar o "o quê") garante reimpressão idêntica depois.

## Passos
1. **Transportes** (`printer_service.py`), interface `Transporte.enviar(bytes) -> None` com timeout:
   - `TcpTransporte(host, porta=9100)`: `socket` com timeout 3–5 s; abrir/fechar a cada job.
   - `UsbTransporte(caminho='/dev/usb/lp0')` (escrita direta no device, requer regra udev — plano geral seção 3) ou `python-escpos` (`escpos.printer.Usb`) para quem precisar de vendor/product id.
   - `SerialTransporte(porta, baud)` via `pyserial` (opcional).
   - Destino vem de `config_emitente.impressora_*_tipo/destino`; `destino` da fila (`caixa|cozinha|bar`) mapeia para a impressora configurada (bar pode usar a da cozinha).
2. **Layout ESC/POS** (`escpos_layout.py`, funções puras → `bytes`, testáveis sem impressora):
   - Helpers: `inicializar()`, `negrito(bool)`, `tamanho(w, h)`, `alinhar(...)`, `linha(esq, dir, largura=48)`, `corte_parcial()`, `qr(dados, tamanho)`.
   - **Codificação:** impressoras BR usam página de código CP860/CP850; enviar `ESC t n` e codificar texto com a mesma codepage (`texto.encode('cp860', errors='replace')`). Testar acentos (ç, ã, é) na impressora real — a tabela varia por modelo; tornar `codepage` configurável.
   - Largura: 48 colunas (fonte A, 80 mm); 42 em fonte B quando necessário.
3. **Comanda de produção:** cabeçalho (mesa/balcão, hora, garçom), itens `impresso_cozinha=0` do **setor** (categoria → `setor_impressao`), quantidade em fonte grande, adicionais indentados, observação destacada (ex.: **SEM CEBOLA**), corte. Um job por setor. Reimpressão marca "2ª VIA". Cancelamento de item imprime "*** CANCELADO ***".
4. **DANFE NFC-e:** no plano 08 (conteúdo obrigatório); aqui entra apenas o suporte a QR Code (`GS ( k`) e código de barras. Se usar ACBrLib, o `ACBrLibPosPrinter`/`NFE_ImprimirDANFE...` gera o DANFE e este serviço só envia — decidir no plano 08 para não gerar dois layouts.
5. **Fila persistente** (`repos/fila_impressao.py`): `enfileirar(destino, bytes)`, `proximos_pendentes(destino, limite)`, `marcar_impresso(id)`, `registrar_erro(id, msg)` (incrementa `tentativas`), `reenfileirar(id)`.
6. **Worker:** loop por destino com **backoff** (2 s, 5 s, 15 s, 30 s, teto 60 s); após N tentativas (ex.: 5) vira `erro` e aparece na UI (badge no drawer "Impressão: 2 pendentes") com botão **Reimprimir**. Preservar ordem (FIFO por destino). Um job travado não bloqueia os outros destinos.
7. **Teste de impressora** (ConfigPage): imprime página com acentos, QR de exemplo e régua de colunas; mostra erro legível (timeout, recusado, permissão).
8. **Detecção de papel/offline:** usar `DLE EOT` (status em tempo real) quando o modelo suporta — opcional; sem suporte, tratar apenas erro de transporte.

## Critérios de aceite
- Desligar a impressora, lançar 3 pedidos, religar: os 3 saem em ordem, sem duplicar.
- Matar o app durante a impressão e reabrir: jobs `pendente` são retomados; nenhum job `impresso` é reimpresso.
- Comanda de cozinha com "ç/ã/é" sai correta no equipamento real.
- UI nunca trava com impressora fora do ar (timeout ≤ 5 s, em thread de trabalho).

## Testes
`escpos_layout` (golden files em bytes), fila (estados e backoff com relógio injetado), `TcpTransporte` contra um servidor `socket` local de teste.

## Riscos
- Duplicidade: marcar `impresso` só após `enviar` retornar sem erro; "enviado mas sem confirmação" pode duplicar uma via em caso de queda — aceitável e preferível a perder pedido.
- Permissão USB (`lp`): erro comum; a mensagem deve apontar a regra udev.

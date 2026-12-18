"""Impressão térmica ESC/POS com fila persistente. Plano: docs/plans/07-impressao-escpos.md."""

from __future__ import annotations

# TODO(07): montar comandas (cozinha/bar) e DANFE NFC-e, enfileirar em `fila_impressao`,
# worker que consome a fila (USB /dev/usb/lp*, TCP 9100 ou ACBrLibPosPrinter).

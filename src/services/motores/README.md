"""Motores fiscales — ACBrLib (recomendado) ou PyNFe (biblioteca).

## Opções

### ACBrLibNFe (RECOMENDADO para produção)
- Biblioteca nativa `.so` Linux 64-bit via `ctypes`
- Implementado em `acbr.py`
- Requer: baixar `libacbrnfe64.so` (assinatura ACBr Pro ou compilar trunk2 LGPL)
- Coloque em `libs/` ou defina `KPDV_LIBS_DIR`
- Vantagens: já cobre NFC-e, contingência, cancelamento, inutilização, DANFE

### PyNFe (biblioteca Python)
- Biblioteca Python pura instalável via `pip install PyNFe`
- O arquivo `pynfe.py` manual foi **deprecatedado** — implementava XML/assinatura na mão
  e estava incorreto (chave inválida, sem assinatura, SOAP simplificado)
- Se quiser usar PyNFe, instale a biblioteca e implemente um motor que delegate
  para ela em vez de montar XML manualmente

## Decisão
Ver `docs/decisoes/0001-motor-fiscal.md` para o razonamento completo.
"""

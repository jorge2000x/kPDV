# Etapa 5: Fiscal simulado

## T5.1 Estados da nota e motor simulado
- **Depende de:** T2.2
- **Arquivos:** kpdv/dominio/nota.py, kpdv/infra/fiscal/{motor,simulado}.py, kpdv/servicos/fiscal.py
- **Fazer:** Numeração, emissão, rejeição, sem conexão, timeout, contingência, fila de transmissão, cancelamento, inutilização (D11 a D15).
- **Testes:**
  - um teste por transição válida e um por inválida
  - test_timeout_consulta_antes_de_reenviar
  - test_rejeitada_reusa_numero
  - test_cancelamento_apos_30min_recusa
- **Aceite:**
  - [ ] nenhum número repetido em 1000 emissões concorrentes

## T5.2 Telas de Notas e emissão no pagamento
- **Depende de:** T5.1, T2.4
- **Arquivos:** kpdv/ui/notas.py, kpdv/ui/qml/notas/, kpdv/ui/qml/pagamento/
- **Fazer:** 'Receber e emitir' (padrão) e 'Receber sem emitir agora'; lista com 'a emitir'; ações por status; exportar XML do mês em zip.
- **Testes:**
  - todos os estados reproduzidos pelo simulado
  - sem conexão não trava a venda
- **Aceite:**
  - [ ] a UI mostra claramente quando o motor é simulado

## T5.3 DANFE e QR Code
- **Depende de:** T5.1, T4.1
- **Arquivos:** kpdv/infra/impressao/documentos.py
- **Fazer:** DANFE NFC-e normal e em contingência, com a marca 'SEM VALOR FISCAL' no simulado.
- **Testes:**
  - comparação de texto; QR presente
- **Aceite:**
  - [ ] conferido contra o manual do DANFE vigente

# Etapa 4: Impressora

## T4.1 Documentos, fila e impressora simulada
- **Depende de:** T3.1
- **Arquivos:** kpdv/infra/impressao/
- **Fazer:** Pré-conta, pedido da cozinha, cancelamento de cozinha, teste (48 colunas, acentos). Fila grava antes de enviar.
- **Testes:**
  - comparação de texto de cada documento
  - test_falha_nao_desfaz_venda
  - test_cozinha_imprime_so_nao_enviados
- **Aceite:**
  - [ ] reimpressão a partir da fila

## T4.2 Driver USB Elgin
- **Depende de:** T4.1
- **Arquivos:** kpdv/infra/impressao/driver.py, packaging/udev/
- **Fazer:** Detectar USB, ESC/POS, guilhotina, regra udev instalada com senha (pkexec), envio em segundo plano. Aurora é imutável: regra em /etc/udev/rules.d, sem instalar pacote.
- **Testes:**
  - testes com dispositivo falso: ausente, sem permissão, desconectado no meio
- **Aceite:**
  - [ ] dono envia foto do cupom de teste correto (B5)

## T4.3 Impressão nas telas
- **Depende de:** T4.1, T3.2
- **Arquivos:** kpdv/ui/impressora.py, botões em venda/ e mesas/
- **Fazer:** Enviar para cozinha, pré-conta, configurar impressora, aviso de fila com tentar de novo.
- **Testes:**
  - erro de impressora aparece na tela e a venda segue
- **Aceite:**
  - [ ] botões só existem com impressora configurada

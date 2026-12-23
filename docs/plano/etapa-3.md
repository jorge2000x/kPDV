# Etapa 3: Mesas

## T3.1 Serviço de mesas
- **Depende de:** T2.2
- **Arquivos:** kpdv/servicos/mesas.py
- **Fazer:** Abrir, transferir, juntar (D9), cancelar, taxa de 10% ligada por padrão e removível.
- **Testes:**
  - test_transferir_para_ocupada_recusa
  - test_juntar_move_itens_e_libera
  - test_juntar_com_pagamento_recusa
  - test_taxa_so_em_mesa
- **Aceite:**
  - [ ] estado da mesa sempre derivado dos pedidos

## T3.2 Tela de Mesas
- **Depende de:** T3.1, T2.4
- **Arquivos:** kpdv/ui/mesas.py, kpdv/ui/qml/mesas/
- **Fazer:** Grade por área, tempo aberta, ações. A grade atualiza após qualquer ação, inclusive feita na Venda. Sem pré-conta ainda.
- **Testes:**
  - abrir, lançar, voltar e ver total atualizado
  - transferir e juntar
- **Aceite:**
  - [ ] três mesas simultâneas sem troca de pedido

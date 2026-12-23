# Etapa 2: Venda

## T2.1 Pedido: lançar, alterar, cancelar
- **Depende de:** T1.1
- **Arquivos:** kpdv/dominio/pedido.py, kpdv/infra/db/repos/pedido.py, kpdv/servicos/venda.py
- **Fazer:** Estados, cópia de nome e preço, D8, D10, desconto no item e na venda, trava após pagamento.
- **Testes:**
  - um teste por regra de 'Pedido e itens' e 'Valores' da ESPEC, com o nome da regra
  - test_mudar_cardapio_nao_altera_pedido_aberto
  - test_item_enviado_nao_muda
- **Aceite:**
  - [ ] nenhuma regra sem teste

## T2.2 Pagamento e divisão
- **Depende de:** T2.1
- **Arquivos:** kpdv/servicos/pagamento.py, tests/servicos/
- **Fazer:** Várias formas, troco só onde `permite_troco`, remover pagamento, dividir igual e por item (D6, D7), concluir venda.
- **Testes:**
  - test_nao_conclui_sem_cobrir
  - test_troco_so_em_dinheiro
  - test_divisao_fecha_no_centavo
- **Aceite:**
  - [ ] pedido concluído fica somente leitura

## T2.3 Tela de Venda
- **Depende de:** T2.1, T0.5
- **Arquivos:** kpdv/ui/venda.py, kpdv/ui/qml/venda/
- **Fazer:** Layout aprovado; item da comanda em duas linhas; atalhos F2 F4 F6 F7 F9; `3*código`; peso digitado. Sem botão de cozinha, pré-conta ou nota ainda.
- **Testes:**
  - lançar pelo teclado, opções obrigatórias, desconto, erro visível na tela
  - captura 1366×768 com 30 itens e nomes longos
- **Aceite:**
  - [ ] nada sobreposto; lista rola; totais sempre visíveis

## T2.4 Tela de Pagamento
- **Depende de:** T2.2, T2.3
- **Arquivos:** kpdv/ui/pagamento.py, kpdv/ui/qml/pagamento/
- **Fazer:** F8: formas, troco, divisão, concluir sem nota.
- **Testes:**
  - receber em duas formas com troco; dividir em 3
- **Aceite:**
  - [ ] dono faz dez vendas só pelo teclado

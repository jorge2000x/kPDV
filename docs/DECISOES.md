# Decisões do plano de implementação

Estas resolvem pontos que a especificação deixa abertos. O dono pode mudar qualquer uma.

## Cálculo
- D1. Arredondamento sempre "meio para cima" no centavo.
- D2. Preço unitário = preço do produto (ou o da opção do grupo `define_preco`) + soma de opção × quantidade.
- D3. Linha = arredonda(unitário × qtd_mil / 1000) − desconto do item. Nunca negativa.
- D4. Total = soma das linhas − desconto da venda + taxa. Taxa = arredonda((soma − desconto) × taxa_bps / 10000).
- D5. Rateios (desconto na nota, combo, divisão por item) usam maior resto, para a soma fechar no centavo.
- D6. Dividir em N partes iguais: os centavos que sobram vão para a primeira.
- D7. Dividir por item: cada pessoa soma seus itens; desconto e taxa são rateados pelo valor.

## Pedido
- D8. Lançar o mesmo produto com as mesmas opções, sem observação e ainda não enviado, soma na mesma linha.
- D9. Transferir só para mesa livre. Juntar é recusado se a origem tiver pagamento.
- D10. Cancelar pedido aberto com pagamento exige remover os pagamentos antes. Motivo: mínimo 5 caracteres.

## Nota
- D11. "A emitir" é pedido concluído sem nota viva. Não é um status gravado.
- D12. O número é reservado na transação de emissão. Reenvio de rejeitada usa o mesmo número.
- D13. Timeout deixa a nota `pendente`; antes de reenviar, consultar pela chave.
- D14. Venda com nota autorizada há mais de 30 minutos não pode ser cancelada pelo app.
- D15. Venda em contingência só pode ser cancelada depois de autorizada.
- D16. Combo: fixo = grupo com mínimo 1, máximo 1 e uma opção. O preço é rateado pelos preços de tabela
  dos componentes; adicionais acompanham o componente principal (o primeiro grupo).

## Bloqueios (não invente resposta)
- B1. Como a taxa de serviço aparece na NFC-e: perguntar ao contador. Bloqueia T6.2.
- B2. CSOSN, NCM, CFOP e classificação de IBS/CBS dos produtos: contador. Bloqueia T6.2.
- B3. Nota emitida depois ("sem emitir agora"): data e prazo aceitos. Contador. Bloqueia T6.4.
- B4. Certificado A1 e credenciamento na SEFAZ-PB. Bloqueia a etapa 6.
- B5. Modelo exato da impressora (i7 ou i7 Plus). Bloqueia o aceite de T4.2.
- B6. Regras de IBS/CBS do Simples para 2027: confirmar na nota técnica vigente (ver ESPEC). Bloqueia T6.2.

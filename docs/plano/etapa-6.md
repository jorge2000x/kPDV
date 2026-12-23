# Etapa 6: Homologação SEFAZ

## T6.1 Configuração fiscal
- **Depende de:** T5.2, T0.7
- **Arquivos:** kpdv/ui/qml/config/, kpdv/servicos/config.py
- **Fazer:** Empresa, certificado A1 (senha no chaveiro), ambiente, série, testar SEFAZ.
- **Testes:**
  - senha não aparece em log nem no banco
- **Aceite:**
  - [ ] 'testar SEFAZ' responde com o certificado do dono (B4)

## T6.2 Motor ACBrLib e dados da nota
- **Depende de:** T6.1
- **Arquivos:** kpdv/infra/fiscal/acbr.py
- **Fazer:** Implementar MotorFiscal. Combo em componentes, rateio de desconto, IBS/CBS. Resolver B1, B2, B6 antes.
- **Testes:**
  - XML válido no schema vigente para: simples, por peso, com opções, combo, com desconto
- **Aceite:**
  - [ ] autorizada em homologação

## T6.3 Cancelar, inutilizar, contingência reais
- **Depende de:** T6.2
- **Arquivos:** kpdv/infra/fiscal/acbr.py
- **Fazer:** Eventos reais e fila de contingência.
- **Testes:**
  - roteiro manual com protocolo de cada evento
- **Aceite:**
  - [ ] SEFAZ aceita os três

## T6.4 Emissão posterior
- **Depende de:** T6.2
- **Arquivos:** kpdv/servicos/fiscal.py
- **Fazer:** Emitir as vendas 'a emitir' conforme resposta de B3.
- **Testes:**
  - regra do contador em teste
- **Aceite:**
  - [ ] dono confirma

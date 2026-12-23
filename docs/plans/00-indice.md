# Sub-planos de implementação — índice

Cada sub-plano detalha **uma peça** do [plano geral](../PLANO_GERAL.md): arquivos, passos, assinaturas, critérios de aceite e testes. Todos seguem o mesmo molde: *Objetivo · Depende de · Arquivos · Passos · Critérios de aceite · Testes · Riscos*.

## Ordem sugerida e dependências

| # | Sub-plano | Fase do roadmap | Depende de |
|---|-----------|-----------------|------------|
| 01 | [Fundação e bootstrap](01-fundacao-bootstrap.md) | 1 | — |
| 02 | [Banco de dados e repositórios](02-banco-de-dados.md) | 1 | 01 |
| 03 | [Cadastros (categorias, produtos, adicionais)](03-cadastros.md) | 2 | 02 |
| 04 | [Models Qt para QML](04-models-qml.md) | 2 | 02, 03 |
| 05 | [Pedido, mesa e pagamento](05-pedido-mesa-pagamento.md) | 2 | 03, 04 |
| 06 | [Caixa (turno, sangria, suprimento)](06-caixa.md) | 2 | 02 |
| 07 | [Impressão ESC/POS e fila](07-impressao-escpos.md) | 3 | 05 |
| 08 | [Motor fiscal e emissão NFC-e](08-motor-fiscal-nfce.md) | 4 | 05, 07 |
| 09 | [Contingência, cancelamento e inutilização](09-contingencia-eventos.md) | 5 | 08 |
| 10 | [Reforma Tributária (IBS/CBS)](10-reforma-tributaria.md) | 5 | 03, 08 |
| 11 | [Telas QML](11-telas-qml.md) | 1–5 (incremental) | cada tela após seu controller |
| 12 | [Configuração e segurança](12-configuracao-seguranca.md) | 1 e 4 | 02 |
| 13 | [Backup e logs](13-backup-logs.md) | 6 | 02 |
| 14 | [Empacotamento](14-empacotamento.md) | 6 | tudo |
| 15 | [Homologação e go-live](15-homologacao-golive.md) | 6 | tudo |

Caminho crítico: 01 → 02 → 03/04 → 05 → 07 → 08 → 09. Os planos 06, 12 e 13 correm em paralelo.

## Convenções valem para todos os planos

- Dinheiro em centavos (`int`); arredondamento em `src/domain/dinheiro.py`.
- Regra de negócio em `src/domain/` (testável sem Qt); SQL em `src/db/repos/`; Qt só adapta.
- Toda operação lenta (SEFAZ, impressora) em `QRunnable`, com **uma conexão SQLite por thread**.
- Mudança de schema = nova migração `NNN_nome.sql`.
- Cada plano termina com testes automatizados; só é "pronto" com os critérios de aceite verificados.

## Desvios deliberados em relação ao plano geral

1. **`src/domain/`** e **`src/db/repos/`** (não existem na árvore original): evitam regra de negócio dentro de models Qt e permitem testar sem PySide6.
2. **Migração `002_complementos.sql`** preenche lacunas do schema: adicionais por item (`itens_pedido_adicionais`), cancelamento de item, dados de cancelamento/tentativas da NFC-e, tabela `inutilizacoes` e `parametros`.
3. **`QApplication`** (e não `QGuiApplication`) em `main.py`: o estilo `org.kde.desktop` depende de QtWidgets.

## Pontos a confirmar com o contador / SEFAZ-PB antes do go-live

O plano geral afirma os valores abaixo; aqui eles são **parâmetros** (tabela `parametros`), justamente porque variam por UF/regime e mudam com Notas Técnicas. Confirme cada um:

- janela de cancelamento da NFC-e (30 min) · limite de CPF obrigatório (R$ 500,00) · prazo de transmissão da contingência (24 h) · prazo de inutilização (dia 10 do mês seguinte) · cronograma de IBS/CBS por regime · CRT/CSOSN/NCM/CFOP de cada produto · credenciamento e CSC.

## Decisões em aberto

- **Motor fiscal: decidido — ACBrLibNFe** ([decisão 0001](../decisoes/0001-motor-fiscal.md)). Pendente: como obter a `.so` (assinatura ACBr Pro × compilar do código LGPL) e confirmar a API da versão baixada (plano 08, passo 0). O contrato `MotorFiscal` permite trocar para ACBrMonitorPLUS ou nfelib se necessário.
- **TEF/maquininha:** fora do escopo; `pagamentos.codigo_autorizacao` aceita preenchimento manual.

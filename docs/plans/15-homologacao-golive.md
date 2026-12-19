# 15 — Homologação, testes e go-live

**Objetivo:** provar em ambiente de homologação todos os cenários fiscais e operacionais antes de ligar a produção.
**Depende de:** tudo · **Fase:** 6.

## 1. Pirâmide de testes
- **Unitários (CI, sem Qt):** `domain/*` (dinheiro, totais, pagamento, validações, payload fiscal, regras de cancelamento/contingência), `db/*` (migração, repos, concorrência), `escpos_layout`, `backup`/`exportacao`.
- **Integração local:** `MotorFalso` (simula autorizada/rejeitada/erro de rede) exercitando `EmitirNfceWorker` + contingência + reconciliação de `pendente`.
- **Qt offscreen (local/CI opcional):** `QT_QPA_PLATFORM=offscreen` — carregar `Main.qml`, instanciar controllers, `QAbstractItemModelTester` nos models.
- **Homologação SEFAZ (manual, com certificado A1 de teste):** checklist abaixo.
- **Hardware real:** impressora(s) da loja (acentos, QR, corte, 80 mm), gaveta de dinheiro (pulso ESC/POS `ESC p`), leitor de código de barras.

## 2. Pré-requisitos em homologação
- Emitente em `ambiente=2`, série própria, CSC **de homologação**, certificado válido, relógio sincronizado (NTP).
- Cardápio com dados fiscais **revisados pelo contador**.

## 3. Checklist de homologação (do plano geral) + critérios verificáveis
| # | Cenário | Evidência |
|---|---|---|
| 1 | Dinheiro com troco | NFC-e autorizada; `vTroco` correto; caixa esperado coerente |
| 2 | Pagamento dividido (Pix + crédito) | `detPag` ×2; soma = `vNF` |
| 3 | CPF na nota; venda > limite | CPF no XML/DANFE; bloqueio sem CPF acima do limite |
| 4 | Desconto item + desconto total + taxa 10% | `vDesc` rateado, `vOutro` = taxa, `vNF` = total do pedido |
| 5 | Cancelamento ≤ janela | evento 110111 no XML; status `cancelada`; estorno no caixa |
| 6 | Cancelamento fora da janela | botão bloqueado e orientação |
| 7 | Queda de internet → contingência → reenvio | `tpEmis=9`, DANFE com aviso, autorizadas após reconectar |
| 8 | Comanda de cozinha + DANFE com QR | QR lido no celular abre a consulta da SEFAZ |
| 9 | Inutilização de buraco | evento aceito; registro em `inutilizacoes` |
| 10 | Troca 2→1, série e próximo número | conferido com o contador; nenhum número de homologação reaproveitado |
| 11 | Backup + restauração em pasta limpa | pedidos, notas e XMLs íntegros |
| 12 | Reinício do app com notas `pendente`/`contingencia` | reconciliação sem duplicidade |
| 13 | Impressora offline durante pedido | pedido não se perde; reimpressão automática |
| 14 | Falta de energia (puxar o cabo/`kill -9`) durante venda | banco íntegro; comanda recuperada |

## 4. Teste de carga e usabilidade
- 200 vendas sintéticas em sequência (script) sem vazamento de memória e com banco < poucos MB.
- Serviço real simulado: 1 operador no caixa + 2 tablets/garçons (se houver fase futura de multi-terminal; hoje 1 terminal).
- Tempo para lançar uma venda de 5 itens e fechar: meta < 30 s por teclado/toque treinado.

## 5. Go-live (dia D)
1. Congelar versão (tag `vX.Y.Z`), backup limpo do banco de homologação para arquivo.
2. Instalar pacote no caixa; novo banco de **produção** (não migrar notas de homologação).
3. Trocar para `ambiente=1`, CSC de produção, série e **próximo número** conforme o contador (confirmação dupla; auditoria).
4. Primeira venda real acompanhada; conferir NFC-e no portal da SEFAZ.
5. Plano de retorno: caixa manual/papel + emissão posterior conforme orientação do contador se o sistema falhar; ter este procedimento impresso.
6. Primeira semana: revisar logs diariamente, conferir fechamento de caixa e relatório de contingência.

## 6. Pós-go-live (rotina mensal)
Exportar XMLs ao contador (`NotasPage → Exportar mês`), verificar buracos de numeração e inutilizar no prazo, conferir validade do A1 e backup externo, aplicar atualizações de NT/ACBrLib em homologação **antes** de produção.

## Critério de "pronto"
Todos os 14 cenários aprovados com evidência arquivada (XML + foto do DANFE), restauração de backup testada e aprovação do contador.

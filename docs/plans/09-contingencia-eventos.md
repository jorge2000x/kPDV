# 09 — Contingência off-line, cancelamento e inutilização

**Objetivo:** continuar vendendo sem internet e cumprir os eventos fiscais obrigatórios.
**Depende de:** 08 · **Fase:** 5.

## Arquivos
`src/services/contingencia.py`, `src/services/fiscal_worker.py` (workers de reenvio/cancelamento/inutilização), `src/db/repos/notas.py`, `src/qml/NotasPage.qml`, `tests/test_contingencia.py`, `tests/test_cancelamento_regras.py`.

## 1. Contingência off-line (`tpEmis = 9`)
**Entrada em contingência:** ao receber `erro_de_rede=True` (timeout, DNS, SEFAZ indisponível) do motor. Sem consultar o usuário.
1. Gerar o XML com `tpEmis=9`, **dhCont** (data/hora de entrada) e **xJust** (justificativa de 15–256 caracteres, ex.: "Falha de comunicação com a SEFAZ").
2. Assinar localmente, calcular QR Code específico de contingência (inclui assinatura do digest conforme a NT vigente), salvar XML, `status='contingencia'`, `tipo_emissao=9`.
3. Imprimir DANFE com aviso de contingência (plano 08, item 5). O cliente leva o comprovante normalmente.
4. Mostrar no `Main.qml` o indicador "Contingência — N notas pendentes".

**Saída / reenvio:**
- `QTimer` a cada `parametros.intervalo_reenvio_contingencia_s` (padrão 300 s) → `ReenviarContingenciaWorker`: primeiro `status_servico()`; se online, transmite as notas `contingencia` em ordem de emissão, uma por vez, respeitando `tentativas_envio`/`ultima_tentativa_em`.
- Retornos: autorizada → `autorizada` (guardar protocolo e XML de retorno); rejeitada → `rejeitada` + alerta visível ao admin (nota emitida ao cliente com dado errado precisa de tratamento: corrigir e, conforme o caso, emitir nova NFC-e/cancelar — decisão com o contador).
- **Prazo:** transmitir dentro de `parametros.prazo_transmissao_contingencia_h` (plano geral: 24 h). Destacar em vermelho na `NotasPage` notas com menos de 4 h para vencer; notificação persistente (`Kirigami.InlineMessage`) ao abrir o app com notas vencendo.
- Reenvio duplicado: antes de reenviar, consultar a chave; se já autorizada, apenas sincronizar o status.
- Tolerar reinício do app: estado todo no SQLite; o timer é recriado no boot.

## 2. Cancelamento de NFC-e
1. Pré-condições (função pura `pode_cancelar(nota, agora, janela_min)`): status `autorizada`; dentro de `parametros.janela_cancelamento_nfce_min` (padrão 30; **confirmar com a SEFAZ-PB**) contados da data/hora de autorização; papel `admin`/`caixa`.
2. Justificativa obrigatória, 15–255 caracteres, validada na UI e no domínio.
3. Worker → `motor.cancelar(chave, protocolo, justificativa)` (evento 110111). Sucesso (cStat 135/155) → `status='cancelada'`, `cancelada_em`, `protocolo_cancelamento`, XML do evento em `xml/AAAA-MM/<chave>-cancelamento.xml`.
4. Efeitos no negócio: estorno no caixa (a venda sai do esperado de dinheiro/relatório do turno) e pedido marcado — definir se o pedido volta a `aberto` para refazer a venda (recomendado: botão "Cancelar e refazer", que reabre o pedido e remove pagamentos).
5. Fora da janela: a NFC-e não pode ser cancelada pelo PDV; orientar o processo previsto pela SEFAZ/contador (não inventar workaround no app).
6. Imprimir comprovante de cancelamento (opcional).
7. Nota em contingência ainda não transmitida: não há o que cancelar na SEFAZ; transmitir e depois cancelar, ou conforme orientação fiscal.

## 3. Inutilização de numeração
1. **Detecção de buracos:** consulta `notas_fiscais` por `(serie, ambiente)`: números ausentes entre o menor e o maior, e `rejeitada` sem reaproveitamento. `Ferramentas → Inutilizar` lista faixas candidatas.
2. Justificativa ≥ 15 caracteres. `motor.inutilizar(serie, ini, fim, just)` (evento de inutilização; cStat 102).
3. Gravar em `inutilizacoes` + criar registros `notas_fiscais.status='inutilizada'` (opcional, para o relatório) + XML em disco.
4. Prazo: até o dia 10 do mês seguinte (plano geral; confirmar). Lembrete automático no dia 1–10 se houver buracos.

## Critérios de aceite (homologação)
- Cortar a rede → vender 3 pedidos → nenhuma trava; 3 notas `contingencia`; religar → as 3 viram `autorizada` em ordem, sem duplicar.
- Cancelar uma nota com 5 min → `cancelada` e evento vinculado visível no XML; com 31+ min → botão desabilitado com explicação.
- Forçar um buraco de numeração e inutilizá-lo com sucesso.
- Reiniciar o app com notas pendentes: nada se perde e o reenvio retoma.

## Testes
Funções puras (`pode_cancelar`, `detectar_buracos`, validação de justificativa); simulador de motor (`MotorFalso`) que devolve `erro_de_rede`/autorizada/rejeitada sob controle do teste, para exercitar a máquina de estados sem SEFAZ.

## Riscos
- Relógio do sistema alterado: usar a data de **autorização** devolvida pela SEFAZ, não só `emitida_em`.
- Contingência prolongada (dias): fila grande de reenvio — processar em lote com pausa e mostrar progresso.

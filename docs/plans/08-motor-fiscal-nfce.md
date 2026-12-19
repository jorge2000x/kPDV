# 08 — Motor fiscal e emissão de NFC-e (modelo 65)

**Objetivo:** gerar, assinar, transmitir e arquivar a NFC-e, imprimir o DANFE e atualizar o estado no SQLite — sem travar o caixa.
**Depende de:** 05, 07, 12 (certificado/CSC) · **Fase:** 4 · **Estado:** contrato `MotorFiscal` e enums prontos em `fiscal_service.py`.

## Arquivos
`src/services/fiscal_service.py` (contrato), `src/services/motores/acbr.py` e/ou `motores/pynfe.py` (novos), `src/domain/fiscal_payload.py`, `src/services/fiscal_worker.py`, `src/db/repos/notas.py`, `tests/test_fiscal_payload.py` (remover skip), `tests/test_notas_repo.py`.

## Decisão tomada: ACBrLibNFe
Registrada em [`docs/decisoes/0001-motor-fiscal.md`](../decisoes/0001-motor-fiscal.md). Plano B: ACBrMonitorPLUS ou nfelib. A seção 3 (PyNFe) fica como referência da alternativa Python pura.

## Passo 0 — Obter a lib e validar a API (1–2 dias, antes de codar)
1. **Conseguir a `.so` Linux 64-bit:** assinatura ACBr Pro (lib compilada) **ou** compilar o `trunk2` (LGPL) com Free Pascal/Lazarus. Colocar em `libs/` (ou `KPDV_LIBS_DIR`); não versionar.
2. **Ler a documentação que acompanha a versão baixada** e anotar em `docs/decisoes/0001-motor-fiscal.md`: nome exato dos arquivos, assinatura de `NFE_Inicializar` (com ou sem *handle*), convenção de buffers/retorno e `NFE_UltimoRetorno`.
3. **Spike em homologação** (`ambiente=2`, certificado A1 de teste): uma NFC-e simples autorizada via script solto, sem UI. Só depois implementar `src/services/motores/acbr.py` (hoje esqueleto com `NotImplementedError`).
4. Critério de saída do passo 0: XML autorizado salvo em disco + DANFE gerado + QR Code lido no celular.

## 1. Payload neutro — `domain/fiscal_payload.py` (puro, sem motor)
`montar_payload(emitente, pedido, itens, pagamentos, numero, serie, ambiente) -> dict` com a estrutura que **ambos** os motores traduzem. Regras:
- Itens: `nItem` sequencial, `cProd`, `cEAN` (GTIN ou `SEM GTIN`), `xProd`, `NCM`, `CEST`, `CFOP`, `uCom`, `qCom`, `vUnCom`, `vProd`, `vDesc` (do **rateio** do plano 05), impostos (ICMS/CSOSN, PIS, COFINS) e, quando cadastrados, IBS/CBS (plano 10). Adicionais pagos entram no valor do item (ou como item próprio — decidir com o contador, mas ser consistente).
- Totais: `vProd`, `vDesc`, `vOutro` (**taxa de serviço**), `vNF = vProd − vDesc + vOutro`. Teste obrigatório: `vNF == total_centavos/100` do pedido.
- Pagamentos (`detPag`): `tPag` (`01/03/04/17/10`), `vPag`; `vTroco` quando há troco; cartão com `tpIntegra` (2 = não integrado / 1 = TEF), CNPJ da credenciadora, bandeira e autorização quando aplicável. Pix com `tPag=17`.
- Consumidor: sem CPF → omitir destinatário ("CONSUMIDOR NÃO IDENTIFICADO"); com CPF/CNPJ → validar dígitos; obrigatório acima do limite (`parametros.limite_cpf_obrigatorio_centavos`, a confirmar com SEFAZ-PB).
- Valores no XML em reais com 2 casas; converter de centavos sem `float` (`Decimal(c) / 100`).
- Dados do emitente vêm de `config_emitente`; `ambiente`, série e CSC idem.

## 2. Motor ACBrLibNFe (`motores/acbr.py`)
- Baixar a ACBrLib Linux 64-bit (`libacbrnfe64.so` e dependências) para `libs/`; carregar com `ctypes.CDLL`. **Confira a assinatura das funções na versão baixada** — versões recentes usam um *handle* (`NFE_Inicializar(&handle, ...)`), as antigas não; a convenção de retorno é `int` + buffer de saída (`char*`, `int* tamanho`), com `NFE_UltimoRetorno` para mensagens.
- Wrapper `AcbrNfe` com: `inicializar(ini_path)`, `configurar(emitente)` (chaves de `[DFe]`, `[NFe]`, `[WebService]`: caminho/senha do PFX, UF, ambiente, CSC, modelo 65, `SalvarArq`, `PathSalvar`, timeout), `finalizar()`; usar `NFE_ConfigGravarValor(sessao, chave, valor)`.
- Emissão: `NFE_LimparLista` → `NFE_CarregarINI(payload_ini)` (converter o payload neutro para o formato INI da ACBrLib) → `NFE_Assinar` → `NFE_Enviar(lote, imprimir=False, sincrono=True...)`. Ler cStat/xMotivo/chave/protocolo do retorno.
- Contingência: configurar forma de emissão offline (`tpEmis=9`) e chamar o fluxo de assinar-sem-enviar (plano 09).
- Todas as chamadas **serializadas por um lock** (a lib mantém estado interno; não é thread-safe entre chamadas concorrentes) e feitas só no worker.
- Isolamento: nenhum `ctypes` fora de `motores/acbr.py`.

## 3. Motor PyNFe (alternativa)
- `pynfe` para montar e assinar o XML (certificado PFX), `requests`/SOAP para o webservice; o `qrcode` e DANFE térmico ficam por conta do projeto (`escpos_layout`).
- QR Code NFC-e: URL da SEFAZ + parâmetros (`chNFe|nVersao|tpAmb|cIdToken|hash`), hash SHA-1 com o CSC — seguir a versão do QR Code vigente na NT; validar com o leitor do celular.
- Esforço extra: acompanhar manualmente schemas e NTs.

## 4. Fluxo de emissão (`EmitirNfceWorker`)
1. **Transação A (síncrona, antes do worker):** `reservar_proximo_numero_nfce` + `INSERT notas_fiscais(status='pendente', serie, numero, ambiente)` — a nota **existe** antes da chamada de rede.
2. Worker: monta payload → motor `.emitir()` → `ResultadoFiscal`.
3. **Transação B:** grava `chave_acesso`, `protocolo`, `cStat/xMotivo`, `url_qrcode`, `caminho_xml`, `status`:
   - cStat 100 → `autorizada`; 150 → autorizada fora de prazo (tratar como autorizada, registrar);
   - rejeição (2xx/4xx…) → `rejeitada` com `motivo_sefaz` legível, nota **não** consome nem libera número sem decisão: rejeição por dado → corrigir e reemitir **com o mesmo número**; número perdido → inutilizar (plano 09);
   - **erro de rede/timeout/SEFAZ fora (cStat 108/109 ou exceção)** → `ResultadoFiscal(erro_de_rede=True)` → fluxo de contingência (plano 09).
4. Salvar o XML em `xml/AAAA-MM/<chave>-nfe.xml` (permissão 0600), caminho no banco.
5. Enfileirar impressão do DANFE (`fila_impressao`, destino `caixa`) e emitir sinal `notaEmitida`.
6. **Idempotência:** se o app cair entre 2 e 3, na reabertura há notas `pendente`: consultar a SEFAZ pela chave (`NFE_Consultar`) antes de reenviar — pode ter sido autorizada.

## 5. DANFE NFC-e (80 mm)
Conteúdo mínimo: emitente (razão, CNPJ, IE, endereço), "DANFE NFC-e — Documento Auxiliar da NFC-e", itens (código, descrição, qtd, un, vl unit, vl total), totais (subtotal, desconto, outras despesas, total), formas de pagamento e troco, tributos aproximados (Lei da Transparência — valor/percentual, se exigido), número/série/data-hora, **chave de acesso em blocos de 4 dígitos**, protocolo/data de autorização, identificação do consumidor, **QR Code**, URL de consulta. Em contingência: aviso "EMITIDA EM CONTINGÊNCIA — Pendente de autorização".

## Critérios de aceite
- Em homologação: nota simples, dividida, com CPF, com desconto + taxa de serviço → todas **autorizadas**, XML salvo, QR lido pelo celular.
- Derrubar a rede: UI continua responsiva; nota entra em contingência (plano 09).
- Matar o app no meio da emissão: ao reabrir, a nota `pendente` é reconciliada sem duplicar número.
- `vNF` do XML == total do pedido em 100% dos casos de teste.

## Riscos
- Certificado A1 vencido / senha errada: validar na ConfigPage (ler PFX, mostrar validade; alertar 30 dias antes).
- Relógio do PC errado → rejeição por data; exibir aviso se a diferença de horário for grande.
- Atualização de NT: isolar em `motores/` e versionar a `.so` em `libs/` com checksum documentado.

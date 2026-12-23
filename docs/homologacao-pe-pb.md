# Homologação NFC-e — PE e PB (roteiro operacional)

Pré-condições e endpoints vivem em `src/services/fiscal_uf.py` (`UFS` +
`SVRS_ENDPOINTS`) — este roteiro é a conferência humana antes de produção.
PE e PB autorizam o modelo 65 pela **SVRS**; credenciamento/CSC são estaduais.

## Antes de emitir (por UF)

- [ ] IE ativa; certificado e-CNPJ A1 importado (Config › Certificado A1)
- [ ] PE: e-Fisco com tipos **83** (homolog) e **84** (prod); CSC na ARE Virtual (máx. 2/ambiente)
- [ ] PB: produção automática p/ CNAE de varejo (senão SER Virtual); homologação por e-mail
      `nfe@sefaz.pb.gov.br` (CNPJ+IE); CSC na SER Virtual (máx. 2/empresa)
- [ ] CSC do ambiente cadastrado (Config › NFC-e, pares separados homolog/prod)

## Cenários do roteiro (repetir por ambiente)

- [ ] Venda dinheiro e PIX estático (`tPag=20`, sem grupo `<card>`)
- [ ] Cartão crédito/débito e PIX dinâmico (`tPag=17`) com `tpIntegra=1` e grupo
      `<card>` (CNPJ da instituição, `cAut`; `tBand` em cartões) — sem ele: rejeição 391
- [ ] Consumidor: PB exige CPF/CNPJ de **R$ 500,00 (rejeição 750)**; PE de **R$ 10.000,00**
- [ ] QR v2 com CSC lido pela câmera apontando para a URL da UF/ambiente certa
- [ ] Contingência offline `tpEmis=9`: mesma série/chave, DANFE “EMITIDA EM CONTINGÊNCIA”,
      transmissão em até **24 h** após reconectar
- [ ] Cancelamento dentro da janela (`RecepcaoEvento` SVRS) e bloqueio fora dela
- [ ] Inutilização de número de série (`NFeInutilizacao` SVRS)
- [ ] PE homologação: se `cStat 878` (`urlChave` divergente), abrir chamado SEFAZ-PE/SVRS —
      instabilidade conhecida ago–out/2026; produção usa `nfce.sefaz.pe.gov.br/nfce/consulta`

## URLs de referência

- SVRS (PE/PB): `nfce.svrs.rs.gov.br` produção / `nfce-homologacao.svrs.rs.gov.br` homologação
- QR PE: prod `nfce.sefaz.pe.gov.br/nfce-web/consultarNFCe` · homolog `nfcehomolog.sefaz.pe.gov.br/nfce-web/consultarNFCe`
- QR PB: prod `www.sefaz.pb.gov.br/nfce` · homolog `www.sefaz.pb.gov.br/nfcehom`
- QR SP: `www.fazenda.sp.gov.br/nfce/qrcode`

# 0001 — Motor fiscal: ACBrLibNFe

**Data:** 2026-12-18 · **Status:** aceita

## Decisão
Usar a **ACBrLibNFe** (biblioteca nativa `.so` carregada via `ctypes`) como motor fiscal do kPDV, atrás do contrato `MotorFiscal` (`src/services/fiscal_service.py`). Plano B, só se surgir atrito: **ACBrMonitorPLUS** (mesma cobertura, processo separado) ou **nfelib** (Python puro) — ver "Alternativas".

## Motivos
- Já cobre contingência off-line, cancelamento, inutilização e DANFE NFC-e térmico com QR Code, que seriam trabalho nosso em PyNFe/nfelib.
- Acompanha as Notas Técnicas (inclui Reforma Tributária) com atualização frequente.
- Opera 100% local, como exige o projeto.

## O que foi verificado (fontes públicas, dez/2026)
- O código-fonte do ACBr (incluindo a ACBrLib) é público em SVN (`https://svn.code.sf.net/p/acbr/code/trunk2`) sob **LGPL** — [Fontes do ACBr](https://projetoacbr.com.br/fontes/).
- Os **binários prontos** (Windows e Linux) são distribuídos mediante assinatura **ACBr Pro**: download liberado só com assinatura ativa, instalação em quantos clientes quiser, sem taxa por terminal; sem renovar, a lib continua funcionando mas o download é perdido — [ACBrLibNFe](https://www.projetoacbr.com.br/downloads/acbrlibnfe/). Preço não consta na página (consultar o site).
- Em discussão do fórum (fev/2025), um moderador afirma que os fontes gratuitos (trunk2) e os do Pro são os mesmos; o Pro entrega a lib compilada e assinada, fórum/Discord privados e SLA — [tópico](https://www.projetoacbr.com.br/forum/topic/82020-acbrlib-%C3%A9-apenas-para-assinantes-pro/).

## Consequências / pendências
1. **Obter a `.so` de um destes jeitos** (decidir antes do plano 08):
   - **A. Assinar o ACBr Pro** — mais simples; inclui suporte e a lib já compilada/assinada.
   - **B. Compilar do trunk2** com Free Pascal/Lazarus no Linux — sem custo de assinatura, porém com o trabalho de manter o ambiente de build a cada atualização. Não encontrei instruções de compilação para Linux nas páginas consultadas; levantar no fórum/documentação do projeto antes de optar por este caminho.
2. **Licença:** LGPL carregada dinamicamente via `ctypes` costuma ser compatível com um app AGPL, mas confirme antes de **redistribuir** a `.so` junto do pacote (plano 14). Se o app só indicar onde instalar a lib, o problema não existe.
3. **API real:** a assinatura das funções (com ou sem *handle*) varia por versão — validar na documentação que acompanha a `.so` baixada antes de implementar `src/services/motores/acbr.py` (hoje é só esqueleto).
4. **Teste de aceite** em homologação: cenários 1–7 do plano 15 com a lib escolhida.

## Alternativas consideradas
| Opção | Por que não agora |
|---|---|
| PyNFe | Esforço alto: DANFE térmico, QR, contingência e NTs por nossa conta |
| nfelib (MIT) | Transmissão SOAP marcada como *beta* pela própria documentação; boa candidata a plano B |
| ACBrMonitorPLUS | Mesmo motor, mais um processo por caixa; plano B se o `ctypes` incomodar |
| API na nuvem (Focus NFe, NFE.io…) | Quebra a premissa de operar sem depender de internet; custo mensal |

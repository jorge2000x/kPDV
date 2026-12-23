"""Configuração fiscal por UF (M5): QR/consulta, limites, SVRS ou SEFAZ própria.

PE e PB autorizam a NFC-e (modelo 65) pela **SVRS** (``nfce.svrs.rs.gov.br``);
o credenciamento e o CSC são estaduais (e-Fisco/SER Virtual) e o QR/consulta
aponta para o portal da UF. SP é a UF de referência da spec, com autorizador
próprio. A ACBrLib resolve os webservices por ``WebService.UF``+Ambiente;
aqui ficam os parâmetros que o *app* usa — nunca hardcoded nos workers.

URLs e regras conferidas no guia SEFAZ-PE/PB (2025/2026): PE homologação tem
instabilidade conhecida de ``urlChave`` (rejeição 878) — por isso o campo
vem vazio e a contingência/consulta usa a URL de produção documentada.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class UfConfig:
    uf: str
    codigo_uf: int
    url_qr_prod: str
    url_qr_homolog: str
    url_chave_prod: str
    url_chave_homolog: str
    limite_cpf_centavos: int
    autorizador: str = "SEFAZ própria"
    janela_cancelamento_min: int = 30
    permite_contingencia: bool = True
    credenciamento_prod: str = ""
    credenciamento_homolog: str = ""

    @property
    def url_consulta_qr(self) -> str:
        """Base de consulta em produção (compatibilidade com código antigo)."""
        return self.url_qr_prod

    def url_qr(self, ambiente: int) -> str:
        return self.url_qr_prod if ambiente == 1 else self.url_qr_homolog

    def url_chave(self, ambiente: int) -> str:
        return self.url_chave_prod if ambiente == 1 else self.url_chave_homolog


# Endpoints SOAP compartilhados PE/PB via SVRS (Guia §6) — referência para o
# roteiro de homologação; a transmissão em si é da ACBrLib (ADR 0001).
SVRS_ENDPOINTS: dict[int, dict[str, str]] = {
    1: {
        "autorizacao": "https://nfce.svrs.rs.gov.br/ws/NfeAutorizacao/NFeAutorizacao4.asmx",
        "retorno": "https://nfce.svrs.rs.gov.br/ws/NfeRetAutorizacao/NFeRetAutorizacao4.asmx",
        "inutilizacao": "https://nfce.svrs.rs.gov.br/ws/nfeinutilizacao/nfeinutilizacao4.asmx",
        "consulta": "https://nfce.svrs.rs.gov.br/ws/NfeConsulta/NfeConsulta4.asmx",
        "status": "https://nfce.svrs.rs.gov.br/ws/NfeStatusServico/NfeStatusServico4.asmx",
        "evento": "https://nfce.svrs.rs.gov.br/ws/recepcaoevento/recepcaoevento4.asmx",
    },
    2: {
        "autorizacao": "https://nfce-homologacao.svrs.rs.gov.br/ws/NfeAutorizacao/NFeAutorizacao4.asmx",
        "retorno": "https://nfce-homologacao.svrs.rs.gov.br/ws/NfeRetAutorizacao/NFeRetAutorizacao4.asmx",
        "inutilizacao": "https://nfce-homologacao.svrs.rs.gov.br/ws/nfeinutilizacao/nfeinutilizacao4.asmx",
        "consulta": "https://nfce-homologacao.svrs.rs.gov.br/ws/NfeConsulta/NfeConsulta4.asmx",
        "status": "https://nfce-homologacao.svrs.rs.gov.br/ws/NfeStatusServico/NfeStatusServico4.asmx",
        "evento": "https://nfce-homologacao.svrs.rs.gov.br/ws/recepcaoevento/recepcaoevento4.asmx",
    },
}


UFS: dict[str, UfConfig] = {
    "SP": UfConfig(
        uf="SP",
        codigo_uf=35,
        url_qr_prod="https://www.fazenda.sp.gov.br/nfce/qrcode",
        url_qr_homolog="https://www.fazenda.sp.gov.br/nfce/qrcode",
        url_chave_prod="https://www.fazenda.sp.gov.br/nfce/qrcode",
        url_chave_homolog="https://www.fazenda.sp.gov.br/nfce/qrcode",
        limite_cpf_centavos=50000,
        autorizador="SEFAZ-SP (próprio)",
        credenciamento_prod="Credenciamento NFC-e na SEFAZ-SP",
        credenciamento_homolog="Credenciamento NFC-e na SEFAZ-SP",
    ),
    "PE": UfConfig(
        uf="PE",
        codigo_uf=26,
        url_qr_prod="http://nfce.sefaz.pe.gov.br/nfce-web/consultarNFCe",
        url_qr_homolog="http://nfcehomolog.sefaz.pe.gov.br/nfce-web/consultarNFCe",
        url_chave_prod="http://nfce.sefaz.pe.gov.br/nfce/consulta",
        url_chave_homolog="",  # instabilidade cStat 878 em homologação (Guia §7)
        limite_cpf_centavos=1000000,  # R$ 10.000,00 (Guia §5.1)
        autorizador="SVRS",
        credenciamento_prod="Manual no e-Fisco — tipos 83 (homolog) + 84 (prod), deferimento imediato",
        credenciamento_homolog="Tipo 83 no e-Fisco (pedir junto com o 84)",
    ),
    "PB": UfConfig(
        uf="PB",
        codigo_uf=25,
        url_qr_prod="http://www.sefaz.pb.gov.br/nfce",
        url_qr_homolog="http://www.sefaz.pb.gov.br/nfcehom",
        url_chave_prod="http://www.sefaz.pb.gov.br/nfce/consulta",
        url_chave_homolog="http://www.sefaz.pb.gov.br/nfcehom",
        limite_cpf_centavos=50000,  # >= R$ 500,00: Rejeição 750 (Guia §2)
        autorizador="SVRS",
        credenciamento_prod="Automático p/ CNAE de varejo; senão SER Virtual (até 1 dia útil)",
        credenciamento_homolog="E-mail nfe@sefaz.pb.gov.br informando CNPJ e IE",
    ),
}


def obter_uf_config(uf: str | None) -> UfConfig:
    """Config da UF do emitente; UF desconhecida usa os padrões nacionais."""
    codigo = (uf or "").strip().upper()
    return UFS.get(codigo) or UfConfig(
        uf=codigo or "SP",
        codigo_uf=35,
        url_qr_prod="",
        url_qr_homolog="",
        url_chave_prod="",
        url_chave_homolog="",
        limite_cpf_centavos=50000,
    )


def endpoint_autorizador(uf: str | None, servico: str, ambiente: int) -> str:
    """URL SOAP do serviço na UF (SVRS para PE/PB; SP resolve via ACBrLib)."""
    cfg = obter_uf_config(uf)
    if cfg.autorizador != "SVRS":
        return ""
    return SVRS_ENDPOINTS.get(ambiente, {}).get(servico, "")

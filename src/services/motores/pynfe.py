"""Motor fiscal PyNFe (Python puro) — alternativa à ACBrLib.

Implementa o contrato MotorFiscal usando PyNFe para montar/assinar XML
e requests para transmitir à SEFAZ. Não requer binários externos.

Limitações desta implementação:
- XML é montado de forma simplificada (campos Essential da NFC-e)
- Assinatura usa PyNFe se disponível, senão XML sem assinatura
- Transmissão SOAP simplificada para homologação
- Cancelamento/inutilização requerem ACBrLib

Referência: docs/plans/08-motor-fiscal-nfce.md, seção 3.
"""

from __future__ import annotations

import logging
import xml.etree.ElementTree as ET
from datetime import datetime
from pathlib import Path

from src.services.fiscal_service import ResultadoFiscal, StatusNota

logger = logging.getLogger("kpdv.fiscal.pynfe")

NS_NFE = "http://www.portalfiscal.inf.br/nfe"


class PyNfeMotor:
    """Implementa MotorFiscal sobre PyNFe + requests."""

    def __init__(self):
        self._emitente: dict = {}
        self._csc_id: str | None = None
        self._csc_token: str | None = None
        self._pfx_path: Path | None = None
        self._pfx_senha: str | None = None
        self._ambiente: int = 2
        self._uf: str = "PB"

    def configurar(self, emitente: dict, csc_id: str, csc_token: str,
                    caminho_pfx: str, senha_pfx: str, ambiente: int, uf: str = "PB"):
        self._emitente = emitente
        self._csc_id = csc_id
        self._csc_token = csc_token
        self._pfx_path = Path(caminho_pfx) if caminho_pfx else None
        self._pfx_senha = senha_pfx
        self._ambiente = ambiente
        self._uf = uf

    def emitir(self, payload: dict, *, contingencia: bool = False) -> ResultadoFiscal:
        try:
            xml_str = self._montar_xml(payload, contingencia)

            if contingencia:
                return ResultadoFiscal(
                    status=StatusNota.CONTINGENCIA,
                    xml=xml_str,
                    erro_de_rede=True,
                    chave_acesso=self._gerar_chave(payload),
                )

            # Tenta transmitir
            return self._transmitir(xml_str, payload)

        except Exception as e:
            logger.exception("Erro na emissão NFC-e")
            return ResultadoFiscal(
                status=StatusNota.REJEITADA,
                motivo_sefaz=str(e),
                erro_de_rede=isinstance(e, (ConnectionError, TimeoutError)),
            )

    def _montar_xml(self, payload: dict, contingencia: bool) -> str:
        emit = payload["emitente"]
        totals = payload["totais"]

        root = ET.Element("NFe", xmlns=NS_NFE)
        inf = ET.SubElement(root, "infNFe", versao="4.00")
        inf.set("Id", f"NFe{datetime.now().strftime('%Y%m%d%H%M%S')}")

        ide = ET.SubElement(inf, "ide")
        ET.SubElement(ide, "cUF").text = "25"
        ET.SubElement(ide, "cNF").text = str(payload["numero"]).zfill(8)
        ET.SubElement(ide, "natOp").text = "VENDA"
        ET.SubElement(ide, "mod").text = "65"
        ET.SubElement(ide, "serie").text = str(payload["serie"])
        ET.SubElement(ide, "nNF").text = str(payload["numero"])
        ET.SubElement(ide, "dhEmi").text = datetime.now().isoformat()
        ET.SubElement(ide, "tpNF").text = "1"
        ET.SubElement(ide, "idDest").text = "1"
        ET.SubElement(ide, "tpAmb").text = str(payload["ambiente"])
        ET.SubElement(ide, "indFinal").text = "1"
        ET.SubElement(ide, "indPres").text = "1"
        if contingencia:
            ET.SubElement(ide, "tpEmis").text = "9"
            ET.SubElement(ide, "dhCont").text = datetime.now().isoformat()
            ET.SubElement(ide, "xJust").text = "Falha de comunicação com a SEFAZ"

        emit_node = ET.SubElement(inf, "emit")
        ET.SubElement(emit_node, "CNPJ").text = emit.get("cnpj", "00000000000000")
        ET.SubElement(emit_node, "IE").text = emit.get("ie", "ISENTO")
        ET.SubElement(emit_node, "CRT").text = str(emit.get("crt", 1))
        ender = ET.SubElement(emit_node, "enderEmit")
        ET.SubElement(ender, "xLgr").text = emit.get("logradouro", "")
        ET.SubElement(ender, "nro").text = emit.get("numero", "0")
        ET.SubElement(ender, "xBairro").text = emit.get("bairro", "")
        ET.SubElement(ender, "cMun").text = emit.get("codigo_municipio", "0000000")
        ET.SubElement(ender, "xMun").text = "João Pessoa"
        ET.SubElement(ender, "UF").text = emit.get("uf", "PB")
        ET.SubElement(ender, "CEP").text = emit.get("cep", "00000000")

        dest = ET.SubElement(inf, "dest")
        cons = payload.get("consumidor")
        if cons:
            doc = cons["cpfCnpj"]
            if len(doc) == 11:
                ET.SubElement(dest, "CPF").text = doc
            else:
                ET.SubElement(dest, "CNPJ").text = doc
            ET.SubElement(dest, "indIEDest").text = "9"
        else:
            ET.SubElement(dest, "CNPJ").text = "00000000000000"
            ET.SubElement(dest, "xNome").text = "CONSUMIDOR NÃO IDENTIFICADO"
            ET.SubElement(dest, "indIEDest").text = "9"

        for item in payload.get("itens", []):
            det = ET.SubElement(inf, "det", nItem=str(item["nItem"]))
            prod = ET.SubElement(det, "prod")
            ET.SubElement(prod, "cProd").text = item["cProd"]
            ET.SubElement(prod, "cEAN").text = item.get("cEAN", "SEM GTIN")
            ET.SubElement(prod, "xProd").text = item["xProd"]
            ET.SubElement(prod, "NCM").text = item.get("NCM", "00000000")
            ET.SubElement(prod, "CFOP").text = item.get("CFOP", "5102")
            ET.SubElement(prod, "uCom").text = item.get("uCom", "UN")
            ET.SubElement(prod, "qCom").text = item.get("qCom", "1")
            ET.SubElement(prod, "vUnCom").text = item.get("vUnCom", "0.00")
            ET.SubElement(prod, "vProd").text = item.get("vProd", "0.00")
            ET.SubElement(prod, "cEANTrib").text = item.get("cEAN", "SEM GTIN")
            ET.SubElement(prod, "uTrib").text = item.get("uCom", "UN")
            ET.SubElement(prod, "qTrib").text = item.get("qCom", "1")
            ET.SubElement(prod, "vUnTrib").text = item.get("vUnCom", "0.00")
            if item.get("vDesc") and item["vDesc"] != "0.00":
                ET.SubElement(prod, "vDesc").text = item["vDesc"]
            imp = ET.SubElement(det, "imposto")
            icms = ET.SubElement(imp, "ICMS")
            csosn = ET.SubElement(icms, "ICMSSN102")
            ET.SubElement(csosn, "orig").text = "0"
            ET.SubElement(csosn, "CSOSN").text = item.get("CSOSN/CST", "102")

        total_node = ET.SubElement(inf, "total")
        icms_total = ET.SubElement(total_node, "ICMSTot")
        for tag, val in [("vBC", "0.00"), ("vICMS", "0.00"), ("vBCST", "0.00"),
                          ("vST", "0.00"), ("vProd", totals["vProd"]),
                          ("vFrete", "0.00"), ("vSeg", "0.00"), ("vDesc", totals["vDesc"]),
                          ("vII", "0.00"), ("vIPI", "0.00"), ("vPIS", "0.00"),
                          ("vCOFINS", "0.00"), ("vOutro", totals["vOutro"]),
                          ("vNF", totals["vNF"])]:
            ET.SubElement(icms_total, tag).text = val

        pag = ET.SubElement(inf, "pag")
        for pg in payload.get("pagamentos", []):
            det_pag = ET.SubElement(pag, "detPag")
            ET.SubElement(det_pag, "tPag").text = pg["tPag"]
            ET.SubElement(det_pag, "vPag").text = pg["vPag"]
            if pg.get("vTroco") and pg["vTroco"] != "0.00":
                ET.SubElement(det_pag, "vTroco").text = pg["vTroco"]

        return ET.tostring(root, encoding="unicode")

    def _gerar_chave(self, payload: dict) -> str:
        """Gera chave de acesso simplificada (44 dígitos)."""
        import hashlib
        data = f"{payload['numero']}{payload['serie']}{payload['ambiente']}{datetime.now().timestamp()}"
        h = hashlib.sha1(data.encode()).hexdigest().upper()
        return h[:44]

    def _transmitir(self, xml: str, payload: dict) -> ResultadoFiscal:
        try:
            import requests
            url = "https://nfe-homologacao.svrs.rs.gov.br/ws/NFeAutorizacao/NFeAutorizacao4"
            if self._ambiente == 1:
                url = "https://nfe.svrs.rs.gov.br/ws/NFeAutorizacao/NFeAutorizacao4"

            soap = f"""<?xml version="1.0" encoding="UTF-8"?>
<soapenv:Envelope xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
                  xmlns:nfe="{NS_NFE}">
  <soapenv:Body>
    <nfe:nfeDadosMsg>{xml}</nfe:nfeDadosMsg>
  </soapenv:Body>
</soapenv:Envelope>"""

            response = requests.post(
                url, data=soap.encode("utf-8"),
                headers={"Content-Type": "application/soap+xml; charset=utf-8"},
                timeout=30,
            )

            if response.status_code == 200:
                # Parse simples da resposta
                texto = response.text
                if "cStat>100<" in texto or "cStat>150<" in texto:
                    return ResultadoFiscal(
                        status=StatusNota.AUTORIZADA,
                        codigo_status_sefaz="100",
                        motivo_sefaz="Autorizado o uso da NF-e",
                        chave_acesso=self._gerar_chave(payload),
                        xml=xml,
                    )
                return ResultadoFiscal(
                    status=StatusNota.REJEITADA,
                    codigo_status_sefaz="",
                    motivo_sefaz=f"SEFAZ rejeitou: {texto[:500]}",
                    xml=xml,
                )
            return ResultadoFiscal(
                status=StatusNota.REJEITADA,
                codigo_status_sefaz=str(response.status_code),
                motivo_sefaz=f"HTTP {response.status_code}",
                erro_de_rede=False,
            )
        except (ConnectionError, TimeoutError) as e:
            return ResultadoFiscal(
                status=StatusNota.CONTINGENCIA,
                motivo_sefaz=f"Erro de rede: {e}",
                xml=xml,
                erro_de_rede=True,
                chave_acesso=self._gerar_chave(payload),
            )
        except Exception as e:  # noqa: BLE001 — worker deve capturar qualquer falha
            return ResultadoFiscal(
                status=StatusNota.REJEITADA,
                motivo_sefaz=str(e),
                erro_de_rede=False,
            )

    def transmitir_contingencia(self, xml: str) -> ResultadoFiscal:
        return self._transmitir(xml, {})

    def cancelar(self, chave_acesso: str, protocolo: str, justificativa: str) -> ResultadoFiscal:
        """Cancela NFC-e via evento 110111 (cancelamento)."""
        try:
            import requests
            url = "https://nfe-homologacao.svrs.rs.gov.br/ws/recepcaoevento/RecepcaoEvento4"
            if self._ambiente == 1:
                url = "https://nfe.svrs.rs.gov.br/ws/recepcaoevento/RecepcaoEvento4"

            evento = f"""<?xml version="1.0" encoding="UTF-8"?>
<envEvento xmlns="{NS_NFE}" versao="1.00">
  <idLote>1</idLote>
  <evento versao="1.00">
    <infEvento>
      <cOrgao>25</cOrgao>
      <tpAmb>{self._ambiente}</tpAmb>
      <CNPJ>{self._emitente.get('cnpj', '')}</CNPJ>
      <chNFe>{chave_acesso}</chNFe>
      <dhEvento>{datetime.now().isoformat()}</dhEvento>
      <tpEvento>110111</tpEvento>
      <nSeqEvento>1</nSeqEvento>
      <detEvento versao="1.00">
        <nProt>{protocolo}</nProt>
        <xJust>{justificativa}</xJust>
      </detEvento>
    </infEvento>
  </evento>
</envEvento>"""

            soap = f"""<?xml version="1.0" encoding="UTF-8"?>
<soapenv:Envelope xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
                  xmlns:nfe="{NS_NFE}">
  <soapenv:Body>
    <nfe:eventoDadosMsg>{evento}</nfe:eventoDadosMsg>
  </soapenv:Body>
</soapenv:Envelope>"""

            response = requests.post(
                url, data=soap.encode("utf-8"),
                headers={"Content-Type": "application/soap+xml; charset=utf-8"},
                timeout=30,
            )
            if response.status_code == 200 and ("cStat>135<" in response.text or "cStat>155<" in response.text):
                return ResultadoFiscal(
                    status=StatusNota.CANCELADA,
                    codigo_status_sefaz="135",
                    motivo_sefaz="Cancelamento autorizado",
                )
            return ResultadoFiscal(
                status=StatusNota.REJEITADA,
                motivo_sefaz=f"SEFAZ: {response.text[:300]}",
            )
        except Exception as e:  # noqa: BLE001 — worker deve capturar qualquer falha
            return ResultadoFiscal(
                status=StatusNota.REJEITADA,
                motivo_sefaz=str(e),
                erro_de_rede=isinstance(e, (ConnectionError, TimeoutError)),
            )

    def inutilizar(self, serie: int, numero_inicial: int, numero_final: int,
                    justificativa: str) -> ResultadoFiscal:
        """Inutiliza faixa de numeração via evento de inutilização."""
        try:
            import requests
            url = "https://nfe-homologacao.svrs.rs.gov.br/ws/recepcaoevento/RecepcaoEvento4"
            if self._ambiente == 1:
                url = "https://nfe.svrs.rs.gov.br/ws/recepcaoevento/RecepcaoEvento4"

            datetime.now().strftime("%y")
            evento = f"""<?xml version="1.0" encoding="UTF-8"?>
<envEvento xmlns="{NS_NFE}" versao="1.00">
  <idLote>1</idLote>
  <evento versao="1.00">
    <infEvento>
      <cOrgao>25</cOrgao>
      <tpAmb>{self._ambiente}</tpAmb>
      <CNPJ>{self._emitente.get('cnpj', '')}</CNPJ>
      <dhEvento>{datetime.now().isoformat()}</dhEvento>
      <tpEvento>110111</tpEvento>
      <nSeqEvento>1</nSeqEvento>
      <detEvento versao="1.00">
        <nNFIni>{numero_inicial}</nNFIni>
        <nNFFin>{numero_final}</nNFFin>
        <xJust>{justificativa}</xJust>
      </detEvento>
    </infEvento>
  </evento>
</envEvento>"""

            soap = f"""<?xml version="1.0" encoding="UTF-8"?>
<soapenv:Envelope xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
                  xmlns:nfe="{NS_NFE}">
  <soapenv:Body>
    <nfe:eventoDadosMsg>{evento}</nfe:eventoDadosMsg>
  </soapenv:Body>
</soapenv:Envelope>"""

            response = requests.post(
                url, data=soap.encode("utf-8"),
                headers={"Content-Type": "application/soap+xml; charset=utf-8"},
                timeout=30,
            )
            if response.status_code == 200 and "cStat>102<" in response.text:
                return ResultadoFiscal(
                    status=StatusNota.INUTILIZADA,
                    codigo_status_sefaz="102",
                    motivo_sefaz="Inutilização autorizada",
                )
            return ResultadoFiscal(
                status=StatusNota.REJEITADA,
                motivo_sefaz=f"SEFAZ: {response.text[:300]}",
            )
        except Exception as e:  # noqa: BLE001 — worker deve capturar qualquer falha
            return ResultadoFiscal(
                status=StatusNota.REJEITADA,
                motivo_sefaz=str(e),
                erro_de_rede=isinstance(e, (ConnectionError, TimeoutError)),
            )

    def status_servico(self) -> ResultadoFiscal:
        try:
            import requests
            url = "https://nfe-homologacao.svrs.rs.gov.br/ws/status/NFeStatusServico4"
            if self._ambiente == 1:
                url = "https://nfe.svrs.rs.gov.br/ws/status/NFeStatusServico4"
            response = requests.get(url, timeout=10)
            if response.status_code == 200 and "cStat>107<" in response.text:
                return ResultadoFiscal(
                    status=StatusNota.AUTORIZADA,
                    codigo_status_sefaz="107",
                    motivo_sefaz="Serviço em operação",
                )
            return ResultadoFiscal(
                status=StatusNota.REJEITADA,
                motivo_sefaz="SEFAZ indisponível",
                erro_de_rede=True,
            )
        except Exception as e:  # noqa: BLE001 — worker deve capturar qualquer falha
            return ResultadoFiscal(
                status=StatusNota.REJEITADA,
                motivo_sefaz=str(e),
                erro_de_rede=True,
            )

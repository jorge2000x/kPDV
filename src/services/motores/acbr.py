"""Motor fiscal baseado na ACBrLibNFe. Decisão: docs/decisoes/0001-motor-fiscal.md.

Carrega a ``.so`` Linux 64-bit via ``ctypes`` e implementa o contrato ``MotorFiscal``.
Requer a biblioteca ACBrLibNFe baixada (assinatura ACBr Pro ou compilada do trunk2 LGPL).

**IMPORTANTE:** As assinaturas das funções ACBrLib variam por versão. Esta implementação
segue o padrão das versões recentes (com ``NFE_Inicializar`` sem handle). Antes de usar
em produção, confira a documentação da versão baixada e ajuste as assinaturas se necessário.

Regras:
- Nenhum ``ctypes`` fora deste módulo.
- Todas as chamadas à lib passam por ``self._lock`` (a lib guarda estado interno).
- Métodos bloqueantes: chame-os só de worker (``QRunnable``), nunca da thread da UI.
"""

from __future__ import annotations

import ctypes
import os
import threading
from pathlib import Path

from src.services.fiscal_service import ResultadoFiscal, StatusNota

NOMES_BIBLIOTECA = ("libacbrnfe64.so", "libacbrnfe.so")


class AcbrLibError(RuntimeError):
    """Falha ao carregar ou usar a ACBrLib."""


def localizar_biblioteca(extra_dirs: tuple[Path, ...] = ()) -> Path | None:
    """Procura a ``.so`` em ``KPDV_LIBS_DIR``, em ``extra_dirs`` e em ``<repo>/libs``."""
    candidatos: list[Path] = []
    env = os.environ.get("KPDV_LIBS_DIR")
    if env:
        candidatos.append(Path(env).expanduser())
    candidatos.extend(extra_dirs)
    candidatos.append(Path(__file__).resolve().parents[3] / "libs")
    for pasta in candidatos:
        for nome in NOMES_BIBLIOTECA:
            arquivo = pasta / nome
            if arquivo.is_file():
                return arquivo
    return None


class AcbrMotor:
    """Implementa ``MotorFiscal`` sobre a ACBrLibNFe via ctypes.

    Fluxo de emissão:
    1. ``NFE_Inicializar`` — inicializa a sessão
    2. ``NFE_ConfigGravarValor`` — configura DF-e, NFe, WebService
    3. ``NFE_LimparLista`` + ``NFE_CarregarINI`` — carrega os dados da NFC-e
    4. ``NFE_Assinar`` — assina o XML
    5. ``NFE_Enviar`` — transmite à SEFAZ
    6. ``NFE_UltimoRetorno`` — lê cStat/xMotivo/chave/protocolo
    """

    def __init__(self, caminho_lib: Path | None = None) -> None:
        self._caminho = caminho_lib or localizar_biblioteca()
        self._lib: ctypes.CDLL | None = None
        self._lock = threading.Lock()
        self._inicializado = False
        self._emitente_config: dict = {}

    @property
    def disponivel(self) -> bool:
        return self._caminho is not None

    def carregar(self) -> None:
        """Carrega a ``.so`` (idempotente)."""
        with self._lock:
            if self._lib is not None:
                return
            if self._caminho is None:
                raise AcbrLibError(
                    "ACBrLibNFe não encontrada. Coloque a .so em libs/ ou defina KPDV_LIBS_DIR "
                    "(veja libs/LEIA-ME.md)."
                )
            try:
                self._lib = ctypes.CDLL(str(self._caminho))
            except OSError as exc:
                raise AcbrLibError(f"Falha ao carregar {self._caminho}: {exc}") from exc

    def configurar(self, emitente: dict, csc_id: str, csc_token: str,
                    caminho_pfx: str, senha_pfx: str, ambiente: int, uf: str = "PB"):
        """Configura a sessão fiscal com os dados do emitente."""
        self._emitente_config = {
            "emitente": emitente, "csc_id": csc_id, "csc_token": csc_token,
            "pfx": caminho_pfx, "senha": senha_pfx, "ambiente": ambiente, "uf": uf,
        }

    def _chamar(self, nome_funcao: str, *args) -> int:
        """Chama uma função da ACBrLib com lock. Retorna o código de retorno."""
        with self._lock:
            if self._lib is None:
                self.carregar()
            func = getattr(self._lib, nome_funcao, None)
            if func is None:
                raise AcbrLibError(f"Função {nome_funcao} não encontrada na ACBrLib")
            return func(*args)

    def _ultimo_retorno(self) -> tuple[int, str]:
        """Lê cStat e xMotivo do último retorno da ACBrLib."""
        with self._lock:
            if self._lib is None:
                return (0, "Biblioteca não carregada")
            try:
                func = self._lib.NFE_UltimoRetorno
                buffer = ctypes.create_string_buffer(1024)
                tamanho = ctypes.c_int(1024)
                func(buffer, ctypes.byref(tamanho))
                return (0, buffer.value.decode("utf-8", errors="replace"))
            except Exception:
                return (0, "Erro ao ler último retorno")

    def _configurar_sessao(self, ini_path: str) -> None:
        """Configura a sessão com o arquivo INI."""
        cfg = self._emitente_config
        if not cfg:
            return
        emit = cfg["emitente"]
        # Configurações básicas via NFE_ConfigGravarValor
        config_map = [
            ("DFe", "PathSalvar", str(Path(ini_path).parent)),
            ("DFe", "Salvar", "1"),
            ("NFe", "Modelo", "65"),
            ("NFe", "Salvar", "1"),
            ("NFe", "Pathsalvar", str(Path(ini_path).parent)),
            ("NFe", "Certificado", cfg["pfx"]),
            ("NFe", "SenhaCertificado", cfg["senha"]),
            ("WebService", "UF", cfg["uf"]),
            ("WebService", "Ambiente", str(cfg["ambiente"])),
            ("NFe", " CSCID", cfg["csc_id"]),
            ("NFe", "CSCToken", cfg["csc_token"]),
        ]
        for sessao, chave, valor in config_map:
            self._chamar(
                "NFE_ConfigGravarValor",
                sessao.encode(), chave.encode(), valor.encode(),
            )

    def emitir(self, payload: dict, *, contingencia: bool = False) -> ResultadoFiscal:
        """Gera, assina e transmite a NFC-e via ACBrLib."""
        if not self.disponivel:
            return ResultadoFiscal(
                status=StatusNota.REJEITADA,
                motivo_sefaz="ACBrLib não encontrada — configure KPDV_LIBS_DIR",
                erro_de_rede=False,
            )
        try:
            self.carregar()
            # Gera arquivo INI temporário a partir do payload
            ini_path = self._payload_para_ini(payload, contingencia)
            self._configurar_sessao(ini_path)

            # Inicializa e carrega a NFC-e
            self._chamar("NFE_Inicializar")
            self._chamar("NFE_LimparLista")
            self._chamar("NFE_CarregarINI", ini_path.encode())

            # Assina
            if self._chamar("NFE_Assinar") != 0:
                _, msg = self._ultimo_retorno()
                return ResultadoFiscal(
                    status=StatusNota.REJEITADA,
                    motivo_sefaz=f"Falha na assinatura: {msg}",
                )

            if contingencia:
                # Em contingência, só salva o XML gerado
                xml = self._ler_xml_gerado()
                return ResultadoFiscal(
                    status=StatusNota.CONTINGENCIA,
                    xml=xml,
                    erro_de_rede=True,
                )

            # Envia à SEFAZ
            resultado = self._chamar("NFE_Enviar", 1, 0, 1)  # lote=1, imprimir=0, sincrono=1
            cstat, msg = self._ultimo_retorno()
            if resultado == 0 and ("100" in msg or "150" in msg):
                return ResultadoFiscal(
                    status=StatusNota.AUTORIZADA,
                    codigo_status_sefaz="100",
                    motivo_sefaz=msg,
                    xml=self._ler_xml_gerado(),
                )
            elif "108" in msg or "109" in msg or "504" in msg:
                return ResultadoFiscal(
                    status=StatusNota.CONTINGENCIA,
                    motivo_sefaz=msg,
                    xml=self._ler_xml_gerado(),
                    erro_de_rede=True,
                )
            return ResultadoFiscal(
                status=StatusNota.REJEITADA,
                codigo_status_sefaz=str(resultado),
                motivo_sefaz=msg,
            )
        except AcbrLibError as e:
            return ResultadoFiscal(
                status=StatusNota.REJEITADA,
                motivo_sefaz=str(e),
            )
        except Exception as e:  # noqa: BLE001 — worker deve capturar qualquer falha
            return ResultadoFiscal(
                status=StatusNota.REJEITADA,
                motivo_sefaz=str(e),
                erro_de_rede=isinstance(e, (ConnectionError, TimeoutError)),
            )

    def transmitir_contingencia(self, xml: str) -> ResultadoFiscal:
        """Reenvia uma NFC-e em contingência."""
        # A ACBrLib reenvia o XML salvo
        try:
            self.carregar()
            self._chamar("NFE_Inicializar")
            # Carrega o XML e envia
            tmp = Path.home() / ".local" / "share" / "pdv-restaurante" / "tmp_cont.xml"
            tmp.parent.mkdir(parents=True, exist_ok=True)
            tmp.write_text(xml, encoding="utf-8")
            self._chamar("NFE_CarregarXML", str(tmp).encode())
            resultado = self._chamar("NFE_Enviar", 1, 0, 1)
            cstat, msg = self._ultimo_retorno()
            if resultado == 0 and ("100" in msg or "150" in msg):
                return ResultadoFiscal(
                    status=StatusNota.AUTORIZADA,
                    codigo_status_sefaz="100",
                    motivo_sefaz=msg,
                    xml=xml,
                )
            return ResultadoFiscal(
                status=StatusNota.REJEITADA,
                motivo_sefaz=msg,
            )
        except Exception as e:  # noqa: BLE001
            return ResultadoFiscal(
                status=StatusNota.REJEITADA,
                motivo_sefaz=str(e),
                erro_de_rede=isinstance(e, (ConnectionError, TimeoutError)),
            )

    def cancelar(self, chave_acesso: str, protocolo: str, justificativa: str) -> ResultadoFiscal:
        """Cancela uma NFC-e autorizada."""
        try:
            self.carregar()
            self._chamar("NFE_Inicializar")
            resultado = self._chamar(
                "NFE_Cancelar",
                chave_acesso.encode(), justificativa.encode(),
                self._emitente_config.get("emitente", {}).get("cnpj", "").encode(),
                1,
            )
            cstat, msg = self._ultimo_retorno()
            if resultado == 0 and ("135" in msg or "155" in msg):
                return ResultadoFiscal(
                    status=StatusNota.CANCELADA,
                    codigo_status_sefaz="135",
                    motivo_sefaz="Cancelamento autorizado",
                )
            return ResultadoFiscal(
                status=StatusNota.REJEITADA,
                motivo_sefaz=msg,
            )
        except Exception as e:  # noqa: BLE001
            return ResultadoFiscal(
                status=StatusNota.REJEITADA,
                motivo_sefaz=str(e),
            )

    def inutilizar(self, serie: int, numero_inicial: int, numero_final: int,
                    justificativa: str) -> ResultadoFiscal:
        """Inutiliza faixa de numeração."""
        try:
            self.carregar()
            self._chamar("NFE_Inicializar")
            ano = __import__("datetime").datetime.now().strftime("%y")
            resultado = self._chamar(
                "NFE_Inutilizar",
                self._emitente_config.get("emitente", {}).get("cnpj", "").encode(),
                justificativa.encode(), ano.encode(), b"65", str(serie).encode(),
                str(numero_inicial).encode(), str(numero_final).encode(),
            )
            cstat, msg = self._ultimo_retorno()
            if resultado == 0 and "102" in msg:
                return ResultadoFiscal(
                    status=StatusNota.INUTILIZADA,
                    codigo_status_sefaz="102",
                    motivo_sefaz="Inutilização autorizada",
                )
            return ResultadoFiscal(
                status=StatusNota.REJEITADA,
                motivo_sefaz=msg,
            )
        except Exception as e:  # noqa: BLE001
            return ResultadoFiscal(
                status=StatusNota.REJEITADA,
                motivo_sefaz=str(e),
            )

    def status_servico(self) -> ResultadoFiscal:
        """Consulta o status do webservice da SEFAZ."""
        try:
            self.carregar()
            self._chamar("NFE_Inicializar")
            self._configurar_sessao("")
            resultado = self._chamar("NFE_StatusServico")
            cstat, msg = self._ultimo_retorno()
            if resultado == 0 and "107" in msg:
                return ResultadoFiscal(
                    status=StatusNota.AUTORIZADA,
                    codigo_status_sefaz="107",
                    motivo_sefaz="Serviço em operação",
                )
            return ResultadoFiscal(
                status=StatusNota.REJEITADA,
                motivo_sefaz=msg,
                erro_de_rede=True,
            )
        except Exception as e:  # noqa: BLE001
            return ResultadoFiscal(
                status=StatusNota.REJEITADA,
                motivo_sefaz=str(e),
                erro_de_rede=True,
            )

    def _payload_para_ini(self, payload: dict, contingencia: bool) -> str:
        """Converte o payload neutro para o formato INI da ACBrLib."""
        import tempfile
        tmp = tempfile.NamedTemporaryFile(mode="w", suffix=".ini", delete=False)
        tmp.write("[Geral]\n")
        tmp.write(f"Modelo=65\n")
        tmp.write(f"Versao=4.00\n")
        tmp.write("[Identificacao]\n")
        tmp.write(f"numero={payload['numero']}\n")
        tmp.write(f"serie={payload['serie']}\n")
        tmp.write(f"ambiente={payload['ambiente']}\n")
        if contingencia:
            tmp.write("tpEmis=9\n")
        tmp.write("[Emitente]\n")
        for k, v in payload["emitente"].items():
            tmp.write(f"{k}={v}\n")
        tmp.write("[Destinatario]\n")
        if payload.get("consumidor"):
            tmp.write(f"CPF_CNPJ={payload['consumidor']['cpfCnpj']}\n")
        else:
            tmp.write("xNome=CONSUMIDOR NAO IDENTIFICADO\n")
        for idx, item in enumerate(payload["itens"], 1):
            tmp.write(f"[Produto{idx:03d}]\n")
            tmp.write(f"cProd={item['cProd']}\n")
            tmp.write(f"xProd={item['xProd']}\n")
            tmp.write(f"NCM={item['NCM']}\n")
            tmp.write(f"CFOP={item['CFOP']}\n")
            tmp.write(f"uCom={item['uCom']}\n")
            tmp.write(f"qCom={item['qCom']}\n")
            tmp.write(f"vUnCom={item['vUnCom']}\n")
            tmp.write(f"vProd={item['vProd']}\n")
            tmp.write(f"[ICMS{idx:03d}]\n")
            tmp.write(f"CSOSN={item.get('CSOSN/CST', '102')}\n")
        tmp.write("[Total]\n")
        for k, v in payload["totais"].items():
            tmp.write(f"{k}={v}\n")
        for idx, pg in enumerate(payload["pagamentos"], 1):
            tmp.write(f"[pag{idx:03d}]\n")
            tmp.write(f"tPag={pg['tPag']}\n")
            tmp.write(f"vPag={pg['vPag']}\n")
        tmp.close()
        return tmp.name

    def _ler_xml_gerado(self) -> str | None:
        """Lê o XML gerado pela ACBrLib do diretório de salvamento."""
        # A ACBrLib salva o XML em PathSalvar — aqui apenas retorna None
        # e o worker salva o XML a partir do payload
        return None

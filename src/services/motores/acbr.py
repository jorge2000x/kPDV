"""Motor fiscal baseado na ACBrLibNFe. Decisão: docs/decisoes/0001-motor-fiscal.md.

Carrega a ``.so`` Linux 64-bit via ``ctypes`` e implementa o contrato ``MotorFiscal``.
Requer a biblioteca ACBrLibNFe baixada (assinatura ACBr Pro ou compilada do trunk2 LGPL).

Correções aplicadas (auditoria v2):
- Buffer de retorno 8192 bytes (respostas SOAP da SEFAZ são grandes)
- ``CSCID`` sem espaço à esquerda
- ``PathSalvar`` com capitalização consistente
- ``NFE_Inicializar`` chamado UMA vez por sessão (com ``_inicializado`` flag)
- ``argtypes``/``restype`` declarados explicitamente

**IMPORTANTE:** As assinaturas das funções ACBrLib variam por versão. Esta implementação
segue o padrão das versões recentes. Antes de usar em produção, confira a documentação
da versão baixada e ajuste as assinaturas se necessário.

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

# Buffer grande para respostas SOAP/erros da SEFAZ
BUFFER_RETORNO = 8192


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

    A sessão é inicializada UMA vez com ``NFE_Inicializar`` e finalizada com
    ``NFE_Finalizar``. Todas as chamadas passam por ``self._lock``.
    """

    def __init__(self, caminho_lib: Path | None = None) -> None:
        self._caminho = caminho_lib or localizar_biblioteca()
        self._lib: ctypes.CDLL | None = None
        self._lock = threading.Lock()
        self._inicializado = False
        self._emitente_config: dict = {}
        self._configurar_tipagem()

    def _configurar_tipagem(self) -> None:
        """Declara argtypes/restype das funções ACBrLib_used.

        Assinaturas típicas da ACBrLibNFe Linux 64-bit (versões recentes).
        CONFIRA contra a versão baixada antes de usar em produção.
        """
        if self._lib is None:
            return
        # NFE_Inicializar() -> int (sem argumentos nas versões recentes)
        try:
            self._lib.NFE_Inicializar.argtypes = []
            self._lib.NFE_Inicializar.restype = ctypes.c_int
        except AttributeError:
            pass
        # NFE_Finalizar() -> void
        try:
            self._lib.NFE_Finalizar.argtypes = []
            self._lib.NFE_Finalizar.restype = None
        except AttributeError:
            pass
        # NFE_ConfigGravarValor(sessao, chave, valor) -> int
        try:
            self._lib.NFE_ConfigGravarValor.argtypes = [
                ctypes.c_char_p, ctypes.c_char_p, ctypes.c_char_p
            ]
            self._lib.NFE_ConfigGravarValor.restype = ctypes.c_int
        except AttributeError:
            pass
        # NFE_CarregarINI(caminho) -> int
        try:
            self._lib.NFE_CarregarINI.argtypes = [ctypes.c_char_p]
            self._lib.NFE_CarregarINI.restype = ctypes.c_int
        except AttributeError:
            pass
        # NFE_Assinar() -> int
        try:
            self._lib.NFE_Assinar.argtypes = []
            self._lib.NFE_Assinar.restype = ctypes.c_int
        except AttributeError:
            pass
        # NFE_Enviar(lote, imprimir, sincrono) -> int
        try:
            self._lib.NFE_Enviar.argtypes = [ctypes.c_int, ctypes.c_int, ctypes.c_int]
            self._lib.NFE_Enviar.restype = ctypes.c_int
        except AttributeError:
            pass
        # NFE_UltimoRetorno(buffer, tamanho) -> void
        try:
            self._lib.NFE_UltimoRetorno.argtypes = [ctypes.c_char_p, ctypes.POINTER(ctypes.c_int)]
            self._lib.NFE_UltimoRetorno.restype = None
        except AttributeError:
            pass

    @property
    def disponivel(self) -> bool:
        return self._caminho is not None

    def carregar(self) -> None:
        """Carrega a ``.so`` (idempotente) e configura a tipagem."""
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
                self._configurar_tipagem()
            except OSError as exc:
                raise AcbrLibError(f"Falha ao carregar {self._caminho}: {exc}") from exc

    def _inicializar_sessao(self) -> None:
        """Inicializa a sessão ACBrLib UMA vez. Idempotente."""
        with self._lock:
            if self._inicializado:
                return
            if self._lib is None:
                self.carregar()
            self._lib.NFE_Inicializar()
            self._inicializado = True

    def finalizar(self) -> None:
        """Finaliza a sessão ACBrLib."""
        with self._lock:
            if self._lib is not None and self._inicializado:
                self._lib.NFE_Finalizar()
                self._inicializado = False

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
        """Lê cStat e xMotivo do último retorno da ACBrLib (buffer 8KB)."""
        with self._lock:
            if self._lib is None:
                return (0, "Biblioteca não carregada")
            try:
                buffer = ctypes.create_string_buffer(BUFFER_RETORNO)
                tamanho = ctypes.c_int(BUFFER_RETORNO)
                self._lib.NFE_UltimoRetorno(buffer, ctypes.byref(tamanho))
                return (0, buffer.value.decode("utf-8", errors="replace"))
            except Exception:  # noqa: BLE001 — ctypes pode falhar de várias formas
                return (0, "Erro ao ler último retorno")

    def _configurar_sessao(self, ini_path: str) -> None:
        """Configura a sessão com os dados do emitente via NFE_ConfigGravarValor."""
        cfg = self._emitente_config
        if not cfg:
            return
        diretorio = str(Path(ini_path).parent) if ini_path else ""
        config_map = [
            ("DFe", "PathSalvar", diretorio),
            ("DFe", "Salvar", "1"),
            ("NFe", "Modelo", "65"),
            ("NFe", "Salvar", "1"),
            ("NFe", "PathSalvar", diretorio),
            ("NFe", "Certificado", cfg["pfx"]),
            ("NFe", "SenhaCertificado", cfg["senha"]),
            ("WebService", "UF", cfg["uf"]),
            ("WebService", "Ambiente", str(cfg["ambiente"])),
            ("NFe", "CSCID", cfg["csc_id"]),
            ("NFe", "CSCToken", cfg["csc_token"]),
        ]
        for sessao, chave, valor in config_map:
            ret = self._chamar(
                "NFE_ConfigGravarValor",
                sessao.encode(), chave.encode(), valor.encode(),
            )
            if ret != 0:
                _, msg = self._ultimo_retorno()
                raise AcbrLibError(
                    f"Falha ao configurar {sessao}.{chave}={valor}: {msg}"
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
            self._inicializar_sessao()
            ini_path = self._payload_para_ini(payload, contingencia)
            self._configurar_sessao(ini_path)

            ret = self._chamar("NFE_LimparLista")
            if ret != 0:
                _, msg = self._ultimo_retorno()
                return ResultadoFiscal(
                    status=StatusNota.REJEITADA,
                    motivo_sefaz=f"Falha ao limpar lista: {msg}",
                )

            ret = self._chamar("NFE_CarregarINI", ini_path.encode())
            if ret != 0:
                _, msg = self._ultimo_retorno()
                return ResultadoFiscal(
                    status=StatusNota.REJEITADA,
                    motivo_sefaz=f"Falha ao carregar INI: {msg}",
                )

            if self._chamar("NFE_Assinar") != 0:
                _, msg = self._ultimo_retorno()
                return ResultadoFiscal(
                    status=StatusNota.REJEITADA,
                    motivo_sefaz=f"Falha na assinatura: {msg}",
                )

            if contingencia:
                return ResultadoFiscal(
                    status=StatusNota.CONTINGENCIA,
                    xml=self._ler_xml_gerado(),
                    erro_de_rede=True,
                )

            resultado = self._chamar("NFE_Enviar", 1, 0, 1)
            _, msg = self._ultimo_retorno()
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
            return ResultadoFiscal(status=StatusNota.REJEITADA, motivo_sefaz=str(e))
        except Exception as e:  # noqa: BLE001 — worker deve capturar qualquer falha
            return ResultadoFiscal(
                status=StatusNota.REJEITADA,
                motivo_sefaz=str(e),
                erro_de_rede=isinstance(e, (ConnectionError, TimeoutError)),
            )

    def transmitir_contingencia(self, xml: str) -> ResultadoFiscal:
        """Reenvia uma NFC-e em contingência."""
        import tempfile
        try:
            self.carregar()
            self._inicializar_sessao()
            with tempfile.NamedTemporaryFile(mode="w", suffix=".xml", delete=False) as tmp:
                tmp.write(xml)
                tmp_path = tmp.name
            try:
                self._chamar("NFE_CarregarXML", tmp_path.encode())
                resultado = self._chamar("NFE_Enviar", 1, 0, 1)
                _, msg = self._ultimo_retorno()
                if resultado == 0 and ("100" in msg or "150" in msg):
                    return ResultadoFiscal(
                        status=StatusNota.AUTORIZADA,
                        codigo_status_sefaz="100",
                        motivo_sefaz=msg,
                        xml=xml,
                    )
                return ResultadoFiscal(status=StatusNota.REJEITADA, motivo_sefaz=msg)
            finally:
                Path(tmp_path).unlink(missing_ok=True)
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
            self._inicializar_sessao()
            cnpj = self._emitente_config.get("emitente", {}).get("cnpj", "")
            resultado = self._chamar(
                "NFE_Cancelar",
                chave_acesso.encode(), justificativa.encode(), cnpj.encode(), 1,
            )
            _, msg = self._ultimo_retorno()
            if resultado == 0 and ("135" in msg or "155" in msg):
                return ResultadoFiscal(
                    status=StatusNota.CANCELADA,
                    codigo_status_sefaz="135",
                    motivo_sefaz="Cancelamento autorizado",
                )
            return ResultadoFiscal(status=StatusNota.REJEITADA, motivo_sefaz=msg)
        except Exception as e:  # noqa: BLE001
            return ResultadoFiscal(status=StatusNota.REJEITADA, motivo_sefaz=str(e))

    def inutilizar(self, serie: int, numero_inicial: int, numero_final: int,
                    justificativa: str) -> ResultadoFiscal:
        """Inutiliza faixa de numeração."""
        try:
            self.carregar()
            self._inicializar_sessao()
            from datetime import datetime
            ano = datetime.now().strftime("%y")
            cnpj = self._emitente_config.get("emitente", {}).get("cnpj", "")
            resultado = self._chamar(
                "NFE_Inutilizar",
                cnpj.encode(), justificativa.encode(), ano.encode(), b"65",
                str(serie).encode(), str(numero_inicial).encode(), str(numero_final).encode(),
            )
            _, msg = self._ultimo_retorno()
            if resultado == 0 and "102" in msg:
                return ResultadoFiscal(
                    status=StatusNota.INUTILIZADA,
                    codigo_status_sefaz="102",
                    motivo_sefaz="Inutilização autorizada",
                )
            return ResultadoFiscal(status=StatusNota.REJEITADA, motivo_sefaz=msg)
        except Exception as e:  # noqa: BLE001
            return ResultadoFiscal(status=StatusNota.REJEITADA, motivo_sefaz=str(e))

    def status_servico(self) -> ResultadoFiscal:
        """Consulta o status do webservice da SEFAZ."""
        try:
            self.carregar()
            self._inicializar_sessao()
            self._configurar_sessao("")
            resultado = self._chamar("NFE_StatusServico")
            _, msg = self._ultimo_retorno()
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
        with tempfile.NamedTemporaryFile(mode="w", suffix=".ini", delete=False) as tmp:
            tmp.write("[Geral]\nModelo=65\nVersao=4.00\n")
            tmp.write("[Identificacao]\n")
            tmp.write(f"numero={payload['numero']}\nserie={payload['serie']}\n")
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
                tmp.write(f"cProd={item['cProd']}\nxProd={item['xProd']}\n")
                tmp.write(f"NCM={item['NCM']}\nCFOP={item['CFOP']}\n")
                tmp.write(f"uCom={item['uCom']}\nqCom={item['qCom']}\n")
                tmp.write(f"vUnCom={item['vUnCom']}\nvProd={item['vProd']}\n")
                tmp.write(f"[ICMS{idx:03d}]\nCSOSN={item.get('CSOSN/CST', '102')}\n")
            tmp.write("[Total]\n")
            for k, v in payload["totais"].items():
                tmp.write(f"{k}={v}\n")
            for idx, pg in enumerate(payload["pagamentos"], 1):
                tmp.write(f"[pag{idx:03d}]\ntPag={pg['tPag']}\nvPag={pg['vPag']}\n")
        return tmp.name

    def _ler_xml_gerado(self) -> str | None:
        """Lê o XML gerado pela ACBrLib. Retorna None (worker salva o XML)."""
        return None

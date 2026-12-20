"""Motor fiscal baseado na ACBrLibNFe. Decisão: docs/decisoes/0001-motor-fiscal.md.

Carrega a ``.so`` Linux 64-bit via ``ctypes`` e implementa o contrato ``MotorFiscal``.
Requer a biblioteca ACBrLibNFe baixada (assinatura ACBr Pro ou compilada do trunk2 LGPL).

Correções aplicadas (auditoria v2/v3):
- Buffer de retorno 8192 bytes (respostas SOAP da SEFAZ são grandes)
- ``CSCID`` sem espaço à esquerda
- ``PathSalvar`` com capitalização consistente
- ``NFE_Inicializar`` chamado UMA vez por sessão (com ``_inicializado`` flag)
- ``argtypes``/``restype`` declarados explicitamente via loop
- Verificação de retorno de configuração e carregamento
- Arquivo temp único para reenvio de contingência
- Verificação de cStat por regex (não substring frágil)

**IMPORTANTE:** As assinaturas das funções ACBrLib variam por versão. Esta implementação
segue o padrão das versões recentes. Antes de usar em produção, confira a documentação
da versão baixada e ajuste as assinaturas se necessário.

Regras:
- Nenhum ``ctypes`` fora deste módulo.
- Cada operação fiscal inteira (inicializar→configurar→limpar/carregar→assinar→
  enviar/consultar→ler resultado/XML) roda sob um único ``self._lock``: a lib
  guarda a nota em estado interno e operações concorrentes não podem intercalar.
- Métodos bloqueantes: chame-os só de worker (``QRunnable``), nunca da thread da UI.
"""

from __future__ import annotations

import ctypes
import logging
import os
import re
import threading
from pathlib import Path

from src.services.fiscal_service import ResultadoFiscal, StatusNota

NOMES_BIBLIOTECA = ("libacbrnfe64.so", "libacbrnfe.so")

# Buffer grande para respostas SOAP/erros da SEFAZ
BUFFER_RETORNO = 8192

# Padrões de cStat da SEFAZ (uso de regex exato, não substring)
_CSTAT_AUTORIZADA = re.compile(r"\b(100|150|151|156)\b")
_CSTAT_CONTINGENCIA = re.compile(r"\b(108|109|504|510)\b")
_CSTAT_CANCELADA = re.compile(r"\b(135|155)\b")
_CSTAT_INUTILIZADA = re.compile(r"\b102\b")
_CSTAT_SERVICO_OK = re.compile(r"\b107\b")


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


# Assinaturas das funções ACBrLib: (nome, argtypes, restype)
_FUNCS_ACBR = [
    ("NFE_Inicializar", [], ctypes.c_int),
    ("NFE_Finalizar", [], None),
    ("NFE_ConfigGravarValor", [ctypes.c_char_p, ctypes.c_char_p, ctypes.c_char_p], ctypes.c_int),
    ("NFE_CarregarINI", [ctypes.c_char_p], ctypes.c_int),
    ("NFE_Assinar", [], ctypes.c_int),
    ("NFE_Enviar", [ctypes.c_int, ctypes.c_int, ctypes.c_int], ctypes.c_int),
    ("NFE_UltimoRetorno", [ctypes.c_char_p, ctypes.POINTER(ctypes.c_int)], None),
    ("NFE_LimparLista", [], ctypes.c_int),
    ("NFE_CarregarXML", [ctypes.c_char_p], ctypes.c_int),
    ("NFE_Cancelar", [ctypes.c_char_p, ctypes.c_char_p, ctypes.c_char_p, ctypes.c_int], ctypes.c_int),
    (
        "NFE_Inutilizar",
        [
            ctypes.c_char_p,
            ctypes.c_char_p,
            ctypes.c_char_p,
            ctypes.c_char_p,
            ctypes.c_char_p,
            ctypes.c_char_p,
            ctypes.c_char_p,
        ],
        ctypes.c_int,
    ),
    ("NFE_StatusServico", [], ctypes.c_int),
    ("NFE_Consultar", [ctypes.c_char_p], ctypes.c_int),
]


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
        """Declara argtypes/restype das funções ACBrLib via loop."""
        if self._lib is None:
            return
        for nome, argtypes, restype in _FUNCS_ACBR:
            func = getattr(self._lib, nome, None)
            if func is not None:
                try:
                    func.argtypes = argtypes
                    func.restype = restype
                except AttributeError:
                    pass

    @property
    def disponivel(self) -> bool:
        return self._caminho is not None

    def carregar(self) -> None:
        """Carrega a ``.so`` (idempotente) e configura a tipagem."""
        with self._lock:
            self._carregar_sem_lock()

    def _carregar_sem_lock(self) -> None:
        """Como ``carregar``, mas pressupõe ``self._lock`` já adquirido.

        ``self._lock`` é um ``threading.Lock`` comum (não reentrante): chamar
        ``carregar()`` de dentro de um bloco ``with self._lock`` deadlocka.
        """
        if self._lib is not None:
            return
        if self._caminho is None:
            raise AcbrLibError(
                "ACBrLibNFe não encontrada. Coloque a .so em libs/ ou defina KPDV_LIBS_DIR (veja libs/LEIA-ME.md)."
            )
        try:
            self._lib = ctypes.CDLL(str(self._caminho))
            self._configurar_tipagem()
        except OSError as exc:
            raise AcbrLibError(f"Falha ao carregar {self._caminho}: {exc}") from exc

    def _inicializar_sessao_sem_lock(self) -> None:
        """Como ``_inicializar_sessao``, mas pressupõe ``self._lock`` adquirido."""
        if self._inicializado:
            return
        if self._lib is None:
            self._carregar_sem_lock()
        lib = self._lib
        if lib is None:
            raise AcbrLibError("biblioteca ACBrLib não carregada")
        lib.NFE_Inicializar()
        self._inicializado = True

    def _inicializar_sessao(self) -> None:
        """Inicializa a sessão ACBrLib UMA vez. Idempotente."""
        with self._lock:
            self._inicializar_sessao_sem_lock()

    def finalizar(self) -> None:
        """Finaliza a sessão ACBrLib."""
        with self._lock:
            if self._lib is not None and self._inicializado:
                self._lib.NFE_Finalizar()
                self._inicializado = False

    def configurar(
        self,
        emitente: dict,
        csc_id: str,
        csc_token: str,
        caminho_pfx: str,
        senha_pfx: str,
        ambiente: int,
        uf: str = "PB",
    ):
        """Configura a sessão fiscal com os dados do emitente."""
        self._emitente_config = {
            "emitente": emitente,
            "csc_id": csc_id,
            "csc_token": csc_token,
            "pfx": caminho_pfx,
            "senha": senha_pfx,
            "ambiente": ambiente,
            "uf": uf,
        }

    def _chamar_sem_lock(self, nome_funcao: str, *args) -> int:
        """Como ``_chamar``, mas pressupõe ``self._lock`` já adquirido."""
        if self._lib is None:
            self._carregar_sem_lock()
        func = getattr(self._lib, nome_funcao, None)
        if func is None:
            raise AcbrLibError(f"Função {nome_funcao} não encontrada na ACBrLib")
        return func(*args)

    def _chamar(self, nome_funcao: str, *args) -> int:
        """Chama uma função da ACBrLib com lock. Retorna o código de retorno."""
        with self._lock:
            return self._chamar_sem_lock(nome_funcao, *args)

    def _ultimo_retorno_sem_lock(self) -> tuple[int, str]:
        """Como ``_ultimo_retorno``, mas pressupõe ``self._lock`` adquirido."""
        if self._lib is None:
            return (0, "Biblioteca não carregada")
        try:
            buffer = ctypes.create_string_buffer(BUFFER_RETORNO)
            tamanho = ctypes.c_int(BUFFER_RETORNO)
            self._lib.NFE_UltimoRetorno(buffer, ctypes.byref(tamanho))
            return (0, buffer.value.decode("utf-8", errors="replace"))
        except Exception:
            return (0, "Erro ao ler último retorno")

    def _ultimo_retorno(self) -> tuple[int, str]:
        """Lê cStat e xMotivo do último retorno da ACBrLib (buffer 8KB)."""
        with self._lock:
            return self._ultimo_retorno_sem_lock()

    def _configurar_sessao(self, ini_path: str) -> None:
        """Configura a sessão via NFE_ConfigGravarValor.

        Pressupõe ``self._lock`` adquirido: a configuração é estado interno
        da sessão e não pode intercalar com outra operação fiscal.
        """
        cfg = self._emitente_config
        if not cfg:
            return
        # A ACBrLib salva os XMLs no PathSalvar: usar o diretório xml/ do app
        # (respeita KPDV_DATA_DIR), não o /tmp do .ini temporário.
        from src import config

        xml_base = config.xml_dir()
        xml_base.mkdir(parents=True, exist_ok=True)
        diretorio = str(xml_base)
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
        _CHAVES_SENSIVEIS = ("senha", "token", "csc", "secret", "password")
        for sessao, chave, valor in config_map:
            ret = self._chamar_sem_lock(
                "NFE_ConfigGravarValor",
                sessao.encode(),
                chave.encode(),
                valor.encode(),
            )
            if ret != 0:
                _, msg = self._ultimo_retorno_sem_lock()
                chave_lower = chave.lower()
                valor_exibido = "***" if any(k in chave_lower for k in _CHAVES_SENSIVEIS) else valor
                raise AcbrLibError(f"Falha ao configurar {sessao}.{chave}={valor_exibido}: {msg}")

    def emitir(self, payload: dict, *, contingencia: bool = False) -> ResultadoFiscal:
        """Gera, assina e transmite a NFC-e via ACBrLib."""
        if not self.disponivel:
            return ResultadoFiscal(
                status=StatusNota.REJEITADA,
                motivo_sefaz="ACBrLib não encontrada — configure KPDV_LIBS_DIR",
                erro_de_rede=False,
            )
        ini_path: str | None = None
        try:
            ini_path = self._payload_para_ini(payload, contingencia)
            # Operação inteira sob um único lock: a lib guarda a nota em estado
            # interno e outra emissão concorrente não pode intercalar etapas.
            with self._lock:
                self._carregar_sem_lock()
                self._inicializar_sessao_sem_lock()
                self._configurar_sessao(ini_path)

                for func_name in ("NFE_LimparLista", "NFE_CarregarINI"):
                    args = (ini_path.encode(),) if func_name == "NFE_CarregarINI" else ()
                    ret = self._chamar_sem_lock(func_name, *args)
                    if ret != 0:
                        _, msg = self._ultimo_retorno_sem_lock()
                        return ResultadoFiscal(
                            status=StatusNota.REJEITADA,
                            motivo_sefaz=f"Falha em {func_name}: {msg}",
                        )

                if self._chamar_sem_lock("NFE_Assinar") != 0:
                    _, msg = self._ultimo_retorno_sem_lock()
                    return ResultadoFiscal(
                        status=StatusNota.REJEITADA,
                        motivo_sefaz=f"Falha na assinatura: {msg}",
                    )

                if contingencia:
                    return ResultadoFiscal(
                        status=StatusNota.CONTINGENCIA,
                        xml=self._ler_xml_gerado(payload),
                        erro_de_rede=True,
                    )

                resultado = self._chamar_sem_lock("NFE_Enviar", 1, 0, 1)
                _, msg = self._ultimo_retorno_sem_lock()
                xml_gerado = self._ler_xml_gerado(payload)
            if resultado == 0 and _CSTAT_AUTORIZADA.search(msg):
                return ResultadoFiscal(
                    status=StatusNota.AUTORIZADA,
                    codigo_status_sefaz="100",
                    motivo_sefaz=msg,
                    xml=xml_gerado,
                )
            if _CSTAT_CONTINGENCIA.search(msg):
                return ResultadoFiscal(
                    status=StatusNota.CONTINGENCIA,
                    motivo_sefaz=msg,
                    xml=xml_gerado,
                    erro_de_rede=True,
                )
            return ResultadoFiscal(
                status=StatusNota.REJEITADA,
                codigo_status_sefaz=str(resultado),
                motivo_sefaz=msg,
            )
        except AcbrLibError as e:
            return ResultadoFiscal(status=StatusNota.REJEITADA, motivo_sefaz=str(e))
        except Exception as e:
            return ResultadoFiscal(
                status=StatusNota.REJEITADA,
                motivo_sefaz=str(e),
                erro_de_rede=isinstance(e, (ConnectionError, TimeoutError)),
            )
        finally:
            if ini_path:
                Path(ini_path).unlink(missing_ok=True)

    def emitir_nfe55(self, payload: dict, *, contingencia: bool = False) -> ResultadoFiscal:
        """Gera, assina e transmite a NF-e modelo 55 via ACBrLib."""
        if not self.disponivel:
            return ResultadoFiscal(
                status=StatusNota.REJEITADA,
                motivo_sefaz="ACBrLib não encontrada — configure KPDV_LIBS_DIR",
                erro_de_rede=False,
            )
        ini_path: str | None = None
        try:
            ini_path = self._payload_nfe55_para_ini(payload, contingencia)
            with self._lock:
                self._carregar_sem_lock()
                self._inicializar_sessao_sem_lock()
                self._configurar_sessao(ini_path)

                for func_name in ("NFE_LimparLista", "NFE_CarregarINI"):
                    args = (ini_path.encode(),) if func_name == "NFE_CarregarINI" else ()
                    ret = self._chamar_sem_lock(func_name, *args)
                    if ret != 0:
                        _, msg = self._ultimo_retorno_sem_lock()
                        return ResultadoFiscal(
                            status=StatusNota.REJEITADA,
                            motivo_sefaz=f"Falha em {func_name}: {msg}",
                        )

                if self._chamar_sem_lock("NFE_Assinar") != 0:
                    _, msg = self._ultimo_retorno_sem_lock()
                    return ResultadoFiscal(
                        status=StatusNota.REJEITADA,
                        motivo_sefaz=f"Falha na assinatura: {msg}",
                    )

                if contingencia:
                    return ResultadoFiscal(
                        status=StatusNota.CONTINGENCIA,
                        xml=self._ler_xml_gerado_nfe55(payload),
                        erro_de_rede=True,
                    )

                resultado = self._chamar_sem_lock("NFE_Enviar", 1, 0, 1)
                _, msg = self._ultimo_retorno_sem_lock()
                xml_gerado = self._ler_xml_gerado_nfe55(payload)
            if resultado == 0 and _CSTAT_AUTORIZADA.search(msg):
                return ResultadoFiscal(
                    status=StatusNota.AUTORIZADA,
                    codigo_status_sefaz="100",
                    motivo_sefaz=msg,
                    xml=xml_gerado,
                )
            if _CSTAT_CONTINGENCIA.search(msg):
                return ResultadoFiscal(
                    status=StatusNota.CONTINGENCIA,
                    motivo_sefaz=msg,
                    xml=xml_gerado,
                    erro_de_rede=True,
                )
            return ResultadoFiscal(
                status=StatusNota.REJEITADA,
                codigo_status_sefaz=str(resultado),
                motivo_sefaz=msg,
            )
        except AcbrLibError as e:
            return ResultadoFiscal(status=StatusNota.REJEITADA, motivo_sefaz=str(e))
        except Exception as e:
            return ResultadoFiscal(
                status=StatusNota.REJEITADA,
                motivo_sefaz=str(e),
                erro_de_rede=isinstance(e, (ConnectionError, TimeoutError)),
            )
        finally:
            if ini_path:
                Path(ini_path).unlink(missing_ok=True)

    def transmitir_contingencia(self, xml: str) -> ResultadoFiscal:
        """Reenvia uma NFC-e em contingência (operação inteira sob lock)."""
        import tempfile

        try:
            with tempfile.NamedTemporaryFile(mode="w", suffix=".xml", delete=False) as tmp:
                tmp.write(xml)
                tmp_path = tmp.name
            try:
                with self._lock:
                    self._carregar_sem_lock()
                    self._inicializar_sessao_sem_lock()
                    ret = self._chamar_sem_lock("NFE_CarregarXML", tmp_path.encode())
                    if ret != 0:
                        _, msg = self._ultimo_retorno_sem_lock()
                        return ResultadoFiscal(
                            status=StatusNota.REJEITADA,
                            motivo_sefaz=f"Falha ao carregar XML: {msg}",
                        )
                    resultado = self._chamar_sem_lock("NFE_Enviar", 1, 0, 1)
                    _, msg = self._ultimo_retorno_sem_lock()
                    xml_protocolado = self._ultimo_xml_salvo() or xml
                if resultado == 0 and _CSTAT_AUTORIZADA.search(msg):
                    # XML protocolado (com protocolo da SEFAZ) é o que a lib
                    # salvou no PathSalvar; o XML de entrada não tem protocolo.
                    return ResultadoFiscal(
                        status=StatusNota.AUTORIZADA,
                        codigo_status_sefaz="100",
                        motivo_sefaz=msg,
                        xml=xml_protocolado,
                    )
                return ResultadoFiscal(status=StatusNota.REJEITADA, motivo_sefaz=msg)
            finally:
                Path(tmp_path).unlink(missing_ok=True)
        except Exception as e:
            return ResultadoFiscal(
                status=StatusNota.REJEITADA,
                motivo_sefaz=str(e),
                erro_de_rede=isinstance(e, (ConnectionError, TimeoutError)),
            )

    def cancelar(self, chave_acesso: str, protocolo: str, justificativa: str) -> ResultadoFiscal:
        """Cancela uma NFC-e autorizada (operação inteira sob lock)."""
        try:
            with self._lock:
                self._carregar_sem_lock()
                self._inicializar_sessao_sem_lock()
                cnpj = self._emitente_config.get("emitente", {}).get("cnpj", "")
                resultado = self._chamar_sem_lock(
                    "NFE_Cancelar",
                    chave_acesso.encode(),
                    justificativa.encode(),
                    cnpj.encode(),
                    1,
                )
                _, msg = self._ultimo_retorno_sem_lock()
            if resultado == 0 and _CSTAT_CANCELADA.search(msg):
                return ResultadoFiscal(
                    status=StatusNota.CANCELADA,
                    codigo_status_sefaz="135",
                    motivo_sefaz="Cancelamento autorizado",
                )
            return ResultadoFiscal(status=StatusNota.REJEITADA, motivo_sefaz=msg)
        except Exception as e:
            return ResultadoFiscal(status=StatusNota.REJEITADA, motivo_sefaz=str(e))

    def inutilizar(self, serie: int, numero_inicial: int, numero_final: int, justificativa: str) -> ResultadoFiscal:
        """Inutiliza faixa de numeração (operação inteira sob lock)."""
        try:
            with self._lock:
                self._carregar_sem_lock()
                self._inicializar_sessao_sem_lock()
                from datetime import datetime

                ano = datetime.now().strftime("%y")
                cnpj = self._emitente_config.get("emitente", {}).get("cnpj", "")
                resultado = self._chamar_sem_lock(
                    "NFE_Inutilizar",
                    cnpj.encode(),
                    justificativa.encode(),
                    ano.encode(),
                    b"65",
                    str(serie).encode(),
                    str(numero_inicial).encode(),
                    str(numero_final).encode(),
                )
                _, msg = self._ultimo_retorno_sem_lock()
            if resultado == 0 and _CSTAT_INUTILIZADA.search(msg):
                return ResultadoFiscal(
                    status=StatusNota.INUTILIZADA,
                    codigo_status_sefaz="102",
                    motivo_sefaz="Inutilização autorizada",
                )
            return ResultadoFiscal(status=StatusNota.REJEITADA, motivo_sefaz=msg)
        except Exception as e:
            return ResultadoFiscal(status=StatusNota.REJEITADA, motivo_sefaz=str(e))

    def status_servico(self) -> ResultadoFiscal:
        """Consulta o status do webservice da SEFAZ (operação inteira sob lock)."""
        try:
            with self._lock:
                self._carregar_sem_lock()
                self._inicializar_sessao_sem_lock()
                self._configurar_sessao("")
                resultado = self._chamar_sem_lock("NFE_StatusServico")
                _, msg = self._ultimo_retorno_sem_lock()
            if resultado == 0 and _CSTAT_SERVICO_OK.search(msg):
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
        except Exception as e:
            return ResultadoFiscal(
                status=StatusNota.REJEITADA,
                motivo_sefaz=str(e),
                erro_de_rede=True,
            )

    def consultar(self, chave_acesso: str) -> ResultadoFiscal:
        """Consulta o status de uma NFC-e pela chave de acesso (sob lock)."""
        try:
            with self._lock:
                self._carregar_sem_lock()
                self._inicializar_sessao_sem_lock()
                resultado = self._chamar_sem_lock("NFE_Consultar", chave_acesso.encode())
                _, msg = self._ultimo_retorno_sem_lock()
            if resultado == 0 and _CSTAT_AUTORIZADA.search(msg):
                # Extrai protocolo da mensagem se possível
                import re as _re

                prot_match = _re.search(r"protocolo[=: ]+(\d+)", msg, _re.IGNORECASE)
                return ResultadoFiscal(
                    status=StatusNota.AUTORIZADA,
                    codigo_status_sefaz="100",
                    motivo_sefaz=msg,
                    protocolo=prot_match.group(1) if prot_match else None,
                )
            if _CSTAT_CONTINGENCIA.search(msg):
                return ResultadoFiscal(
                    status=StatusNota.CONTINGENCIA,
                    motivo_sefaz=msg,
                    erro_de_rede=True,
                )
            return ResultadoFiscal(
                status=StatusNota.REJEITADA,
                motivo_sefaz=msg,
            )
        except Exception as e:
            return ResultadoFiscal(
                status=StatusNota.REJEITADA,
                motivo_sefaz=str(e),
                erro_de_rede=isinstance(e, (ConnectionError, TimeoutError)),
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
                if pg.get("vTroco") and pg["vTroco"] != "0.00":
                    tmp.write(f"vTroco={pg['vTroco']}\n")
                tmp.write(f"tpIntegra={pg.get('tpIntegra', 2)}\n")
                card = pg.get("card") or {}
                if card.get("CNPJ"):
                    tmp.write(f"CNPJPag={card['CNPJ']}\n")
                if card.get("tBand"):
                    tmp.write(f"tBand={card['tBand']}\n")
                if card.get("cAut"):
                    tmp.write(f"cAut={card['cAut']}\n")
        return tmp.name

    def _payload_nfe55_para_ini(self, payload: dict, contingencia: bool) -> str:
        """Converte o payload NF-e 55 para o formato INI da ACBrLib."""
        import tempfile

        dest = payload["destinatario"]
        with tempfile.NamedTemporaryFile(mode="w", suffix=".ini", delete=False) as tmp:
            tmp.write("[Geral]\nModelo=55\nVersao=4.00\n")
            tmp.write("[Identificacao]\n")
            tmp.write(f"numero={payload['numero']}\nserie={payload['serie']}\n")
            tmp.write(f"ambiente={payload['ambiente']}\n")
            if contingencia:
                tmp.write("tpEmis=9\n")
            tmp.write("[Emitente]\n")
            for k, v in payload["emitente"].items():
                tmp.write(f"{k}={v}\n")
            tmp.write("[Destinatario]\n")
            tmp.write(f"CPF_CNPJ={dest['cpfCnpj']}\n")
            tmp.write(f"xNome={dest['nome']}\n")
            tmp.write(f"indIEDest={dest['indIEDest']}\n")
            if dest.get("inscricaoEstadual"):
                tmp.write(f"IE={dest['inscricaoEstadual']}\n")
            if dest.get("email"):
                tmp.write(f"email={dest['email']}\n")
            if dest.get("telefone"):
                tmp.write(f"fone={dest['telefone']}\n")
            tmp.write("[Endereco]\n")
            if dest.get("logradouro"):
                tmp.write(f"xLgr={dest['logradouro']}\n")
            if dest.get("numero"):
                tmp.write(f"nro={dest['numero']}\n")
            if dest.get("complemento"):
                tmp.write(f"xCpl={dest['complemento']}\n")
            if dest.get("bairro"):
                tmp.write(f"xBairro={dest['bairro']}\n")
            if dest.get("cep"):
                tmp.write(f"CEP={dest['cep']}\n")
            if dest.get("municipio"):
                tmp.write(f"xMun={dest['municipio']}\n")
            if dest.get("codigoMunicipioIBGE"):
                tmp.write(f"cMun={dest['codigoMunicipioIBGE']}\n")
            if dest.get("uf"):
                tmp.write(f"UF={dest['uf']}\n")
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
                if pg.get("vTroco") and pg["vTroco"] != "0.00":
                    tmp.write(f"vTroco={pg['vTroco']}\n")
                tmp.write(f"tpIntegra={pg.get('tpIntegra', 2)}\n")
                card = pg.get("card") or {}
                if card.get("CNPJ"):
                    tmp.write(f"CNPJPag={card['CNPJ']}\n")
                if card.get("tBand"):
                    tmp.write(f"tBand={card['tBand']}\n")
                if card.get("cAut"):
                    tmp.write(f"cAut={card['cAut']}\n")
        return tmp.name

    def _ler_xml_gerado_nfe55(self, payload: dict) -> str | None:
        """Lê o XML NF-e 55 gerado pela ACBrLib do diretório de salvamento."""
        return self._ler_xml_gerado(payload, prefixo="nfe55")

    def _ler_xml_gerado(self, payload: dict, prefixo: str = "nfe") -> str | None:
        """Lê o XML gerado pela ACBrLib do diretório de salvamento.

        O nome exato que a ACBrLib usa no ``PathSalvar`` varia por versão
        (tipicamente ``<chave>-nfe.xml``). Estratégia: caminho exato legado
        primeiro; depois o ``*<prefixo>-<serie>-<numero>.xml`` mais recente
        sob ``xml/``; por último, qualquer ``*.xml`` mais recente (cobre o
        nome por chave de acesso, gravado neste instante, só por esta chamada
        sob ``self._lock``).
        """
        import logging

        try:
            from src import config

            numero = payload.get("numero", 0)
            serie = payload.get("serie", 0)
            base = config.xml_dir()
            mes = __import__("datetime").datetime.now().strftime("%Y-%m")
            exato = base / mes / f"{prefixo}-{serie}-{numero}.xml"
            if exato.exists():
                return exato.read_text(encoding="utf-8")
            padrao = f"*{prefixo}-{serie}-{numero}.xml"
            candidatos = sorted(base.rglob(padrao), key=lambda p: p.stat().st_mtime, reverse=True)
            if candidatos:
                return candidatos[0].read_text(encoding="utf-8")
            recentes = sorted(base.rglob("*.xml"), key=lambda p: p.stat().st_mtime, reverse=True)
            if recentes and numero:
                return recentes[0].read_text(encoding="utf-8")
        except Exception as e:
            logging.getLogger("kpdv").debug(f"Falha ao ler XML gerado: {e}")
        return None

    def _ultimo_xml_salvo(self) -> str | None:
        """XML protocolado mais recente em ``xml/`` (pós-envio de contingência)."""
        try:
            from src import config

            base = config.xml_dir()
            recentes = sorted(base.rglob("*.xml"), key=lambda p: p.stat().st_mtime, reverse=True)
            if recentes:
                return recentes[0].read_text(encoding="utf-8")
        except Exception:
            logging.getLogger("kpdv").debug("falha ignorada (best-effort)")
        return None

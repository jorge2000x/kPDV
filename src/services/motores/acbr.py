"""Motor fiscal baseado na ACBrLibNFe. Decisão: docs/decisoes/0001-motor-fiscal.md.

ESTADO: esqueleto. O carregamento da biblioteca e o lock já funcionam; as chamadas fiscais
levantam ``NotImplementedError`` de propósito. Antes de implementá-las, execute o passo 0 do
plano 08: baixe/compile a ``.so`` e confira, na documentação da versão em uso, o nome dos
arquivos, a assinatura de ``NFE_Inicializar`` (com ou sem *handle*) e a convenção de buffers.
Não adivinhe a API: um erro aqui vira corrupção de memória, não exceção Python.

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

from src.services.fiscal_service import ResultadoFiscal

# Nomes esperados no Linux 64-bit; CONFIRA contra a versão baixada.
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
    """Implementa ``MotorFiscal`` sobre a ACBrLibNFe."""

    def __init__(self, caminho_lib: Path | None = None) -> None:
        self._caminho = caminho_lib or localizar_biblioteca()
        self._lib: ctypes.CDLL | None = None
        self._lock = threading.Lock()

    @property
    def disponivel(self) -> bool:
        return self._caminho is not None

    def carregar(self) -> None:
        """Carrega a ``.so`` (idempotente). Não inicializa a sessão fiscal."""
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

    # --- contrato MotorFiscal (ver src/services/fiscal_service.py) -----------------------
    def emitir(self, payload: dict, *, contingencia: bool = False) -> ResultadoFiscal:
        raise NotImplementedError("Plano 08, passo 0: validar a API da ACBrLib antes de implementar")

    def transmitir_contingencia(self, xml: str) -> ResultadoFiscal:
        raise NotImplementedError("Plano 09")

    def cancelar(self, chave_acesso: str, protocolo: str, justificativa: str) -> ResultadoFiscal:
        raise NotImplementedError("Plano 09")

    def inutilizar(
        self, serie: int, numero_inicial: int, numero_final: int, justificativa: str
    ) -> ResultadoFiscal:
        raise NotImplementedError("Plano 09")

    def status_servico(self) -> ResultadoFiscal:
        raise NotImplementedError("Plano 08")

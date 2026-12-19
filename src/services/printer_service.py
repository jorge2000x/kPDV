"""Transportes de impressão ESC/POS (TCP, USB, Serial) e consumo da fila.

Plano: docs/plans/07-impressao-escpos.md.
Cada transporte implementa ``enviar(conteudo: bytes) -> None`` e levanta
``ErroImpressao`` em caso de falha. Chamadas bloqueantes: use em worker.
"""

from __future__ import annotations

import os
import socket
import stat
from typing import Protocol


class ErroImpressao(Exception):
    """Falha de transporte (timeout, recusado, permissão, device ausente)."""


class Transporte(Protocol):
    def enviar(self, conteudo: bytes) -> None:
        ...


class TcpTransporte:
    """Impressora de rede via socket TCP (porta 9100 é o padrão ESC/POS)."""

    def __init__(self, host: str, porta: int = 9100, timeout: float = 5.0):
        self.host = host
        self.porta = porta
        self.timeout = timeout

    def enviar(self, conteudo: bytes) -> None:
        try:
            with socket.create_connection((self.host, self.porta), timeout=self.timeout) as sock:
                sock.sendall(conteudo)
        except TimeoutError as e:
            raise ErroImpressao(f"timeout ao conectar em {self.host}:{self.porta}") from e
        except ConnectionRefusedError as e:
            raise ErroImpressao(f"conexão recusada em {self.host}:{self.porta}") from e
        except OSError as e:
            raise ErroImpressao(f"erro de rede: {e}") from e


class UsbTransporte:
    """Escrita direta no device USB (/dev/usb/lp0). Requer regra udev (grupo lp)."""

    def __init__(self, caminho: str = "/dev/usb/lp0"):
        self.caminho = caminho

    def enviar(self, conteudo: bytes) -> None:
        try:
            # Abre sem O_CREAT para não criar arquivo comum em /dev
            fd = os.open(self.caminho, os.O_WRONLY)
            try:
                # Confirma que é um device character, não arquivo comum
                if not stat.S_ISCHR(os.fstat(fd).st_mode):
                    raise ErroImpressao(
                        f"{self.caminho} não é um device character. "
                        "Verifique a regra udev (grupo lp)."
                    )
                os.write(fd, conteudo)
            finally:
                os.close(fd)
        except FileNotFoundError as e:
            raise ErroImpressao(
                f"device {self.caminho} não encontrado. "
                "Verifique a regra udev (grupo lp) — plano geral seção 3."
            ) from e
        except PermissionError as e:
            raise ErroImpressao(
                f"permissão negada em {self.caminho}. "
                "Adicione o usuário ao grupo lp: sudo usermod -aG lp $USER"
            ) from e
        except OSError as e:
            raise ErroImpressao(f"erro ao escrever em {self.caminho}: {e}") from e


class SerialTransporte:
    """Impressora serial via pyserial (opcional)."""

    def __init__(self, porta: str = "/dev/ttyUSB0", baud: int = 9600, timeout: float = 5.0):
        self.porta = porta
        self.baud = baud
        self.timeout = timeout

    def enviar(self, conteudo: bytes) -> None:
        try:
            import serial
        except ImportError as e:
            raise ErroImpressao("pyserial não instalado (pip install pyserial)") from e
        try:
            with serial.Serial(self.porta, self.baud, timeout=self.timeout) as ser:
                ser.write(conteudo)
        except serial.SerialException as e:
            raise ErroImpressao(f"erro serial em {self.porta}: {e}") from e


def transporte_por_config(tipo: str, destino: str | None) -> Transporte:
    """Cria o transporte a partir de config_emitente.impressora_*_tipo/destino."""
    if tipo == "tcp":
        if not destino or ":" not in destino:
            raise ErroImpressao(f"destino TCP inválido: {destino!r} (use host:porta)")
        host, _, porta_str = destino.rpartition(":")
        return TcpTransporte(host, int(porta_str or 9100))
    if tipo == "usb":
        return UsbTransporte(destino or "/dev/usb/lp0")
    if tipo == "serial":
        return SerialTransporte(destino or "/dev/ttyUSB0")
    raise ErroImpressao(f"tipo de impressora inválido: {tipo!r}")


def transporte_fallback(cfg, tipo: str, destino: str | None) -> Transporte | None:
    """Impressora reserva para o destino principal (K-2): outra estação configurada."""
    pares = [
        (cfg.impressora_caixa_tipo, cfg.impressora_caixa_destino),
        (cfg.impressora_cozinha_tipo, cfg.impressora_cozinha_destino),
        (getattr(cfg, "impressora_bar_tipo", "tcp"), getattr(cfg, "impressora_bar_destino", None)),
    ]
    for tipo_alt, destino_alt in pares:
        if destino_alt and (tipo_alt, destino_alt) != (tipo, destino):
            try:
                return transporte_por_config(tipo_alt, destino_alt)
            except ErroImpressao:
                continue
    return None


def _config_por_setor(cfg, setor: str) -> tuple[str, str | None]:
    """(tipo, destino) do setor; bar sem destino cai para a cozinha."""
    if setor == "caixa":
        return cfg.impressora_caixa_tipo, cfg.impressora_caixa_destino
    if setor == "bar" and getattr(cfg, "impressora_bar_destino", None):
        return cfg.impressora_bar_tipo, cfg.impressora_bar_destino
    return cfg.impressora_cozinha_tipo, cfg.impressora_cozinha_destino


def transporte_por_setor(conn, setor: str) -> Transporte:
    """Roteia impressão por setor (cozinha, bar, caixa) com fallback.

    Usa categorias.setor_impressao para determinar qual impressora usar.
    Fallback para cozinha se bar não estiver configurado.
    """
    from src.db.repos import config_emitente as config_repo
    cfg = config_repo.obter(conn)
    tipo, destino = _config_por_setor(cfg, setor)
    if not destino:
        raise ErroImpressao(f"Impressora de setor '{setor}' não configurada")
    return transporte_por_config(tipo, destino)


def transporte_fallback_por_setor(conn, setor: str) -> Transporte | None:
    """Transporte reserva do setor (outra impressora configurada, K-2)."""
    from src.db.repos import config_emitente as config_repo
    cfg = config_repo.obter(conn)
    tipo, destino = _config_por_setor(cfg, setor)
    return transporte_fallback(cfg, tipo, destino)


def teste_impressao(transporte: Transporte) -> bytes:
    """Página de teste: acentos, QR de exemplo e régua de colunas."""
    from src.services import escpos_layout as lay

    parts = [lay.inicializar(), lay.centralizar("TESTE DE IMPRESSORA")]
    parts.append(lay.separador("="))
    parts.append(lay.linha_simples("Acentuação: ç ã é õ á ê"))
    parts.append(lay.linha_simples("0123456789"))
    parts.append(lay.linha("Item", "R$ 10,00"))
    parts.append(lay.linha("Açúcar", "R$  1,50"))
    parts.append(lay.separador("-"))
    parts.append(lay.centralizar("QR Code de exemplo:"))
    parts.append(lay.qr_code("https://exemplo.com/teste"))
    # Página de teste também pulsa a gaveta (S-4: texto + QR + corte + gaveta)
    parts.append(lay.abrir_gaveta())
    parts.append(lay.alimentacao(1))
    parts.append(lay.corte_parcial())
    conteudo = b"".join(parts)
    transporte.enviar(conteudo)
    return conteudo

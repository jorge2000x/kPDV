"""Janelas de período dos filtros de tela (datas no horário local, ``YYYY-MM-DD``)."""

from __future__ import annotations

from datetime import date, timedelta

PERIODOS = ("todos", "hoje", "7d", "mes_atual", "mes_anterior")


def intervalo_periodo(periodo: str, hoje: date) -> tuple[str, str] | None:
    """Retorna ``(inicio, fim)`` com ``fim`` exclusivo, ou ``None`` para ``todos``.

    Levanta ``ValueError`` para período desconhecido.
    """
    if periodo == "todos":
        return None
    if periodo == "hoje":
        inicio, fim = hoje, hoje + timedelta(days=1)
    elif periodo == "7d":
        inicio, fim = hoje - timedelta(days=6), hoje + timedelta(days=1)
    elif periodo == "mes_atual":
        inicio = hoje.replace(day=1)
        fim = (inicio + timedelta(days=32)).replace(day=1)
    elif periodo == "mes_anterior":
        fim = hoje.replace(day=1)
        inicio = (fim - timedelta(days=1)).replace(day=1)
    else:
        raise ValueError(f"Período desconhecido: {periodo}")
    return inicio.isoformat(), fim.isoformat()

"""Máquina de estados do pedido e do item (M2/V-1, ciclo do §2.3).

O estado *persistido* continua sendo ``pedidos.status`` grosseiro
(``aberto``/``fechado``/``cancelado``, com CHECK da migração 001) — todo o
relato/QML existente depende dele. O estado fino da especificação vive na
coluna ``pedidos.estado`` (migração 017) e é governado por este módulo:

    aberto -> parcial_enviado -> aguardando_producao -> pronto -> entregue
    entregue -> pre_conta -> aguardando_pagamento -> parcialmente_pago -> fechado
    pre_conta -> aberto                  (voltar ao consumo, com permissão)
    aberto/parcial_enviado -> cancelado  (com permissão e motivo)

Extensões operacionais além do diagrama (necessárias ao sync de envio):
``parcial_enviado -> aberto`` (todos os enviados foram cancelados) e
``aguardando_producao -> parcial_enviado`` (cancelamento pós-envio), além de
``aguardando_pagamento -> fechado`` (pagamento integral na primeira parcela).

Transição inválida levanta ``InvalidTransition``; quem chama registra em
``audit_log`` via serviço (nunca via trigger).
"""

from __future__ import annotations

from enum import StrEnum

from src.domain.erros import InvalidTransitionError


class StatusPedido(StrEnum):
    ABERTO = "aberto"
    PARCIAL_ENVIADO = "parcial_enviado"
    AGUARDANDO_PRODUCAO = "aguardando_producao"
    PRONTO = "pronto"
    ENTREGUE = "entregue"
    PRE_CONTA = "pre_conta"
    AGUARDANDO_PAGAMENTO = "aguardando_pagamento"
    PARCIALMENTE_PAGO = "parcialmente_pago"
    FECHADO = "fechado"
    CANCELADO = "cancelado"


class StatusItem(StrEnum):
    PENDING = "pending"
    SENT = "sent"
    PRODUCING = "producing"
    READY = "ready"
    SERVED = "served"
    CANCELLED = "cancelled"


TRANSICOES_PEDIDO: dict[StatusPedido, frozenset[StatusPedido]] = {
    StatusPedido.ABERTO: frozenset(
        {
            StatusPedido.PARCIAL_ENVIADO,
            StatusPedido.CANCELADO,
            StatusPedido.PRE_CONTA,  # extensão: caixa pede a conta a qualquer momento
        }
    ),
    StatusPedido.PARCIAL_ENVIADO: frozenset(
        {
            StatusPedido.AGUARDANDO_PRODUCAO,
            StatusPedido.ABERTO,
            StatusPedido.CANCELADO,
            StatusPedido.PRE_CONTA,
        }
    ),
    StatusPedido.AGUARDANDO_PRODUCAO: frozenset(
        {
            StatusPedido.PRONTO,
            StatusPedido.PARCIAL_ENVIADO,
            StatusPedido.PRE_CONTA,
        }
    ),
    StatusPedido.PRONTO: frozenset({StatusPedido.ENTREGUE, StatusPedido.PRE_CONTA}),
    StatusPedido.ENTREGUE: frozenset({StatusPedido.PRE_CONTA}),
    StatusPedido.PRE_CONTA: frozenset(
        {
            StatusPedido.ABERTO,  # voltar ao consumo (com permissão)
            StatusPedido.AGUARDANDO_PAGAMENTO,
        }
    ),
    StatusPedido.AGUARDANDO_PAGAMENTO: frozenset(
        {
            StatusPedido.PARCIALMENTE_PAGO,
            StatusPedido.FECHADO,  # pagamento integral na primeira parcela
        }
    ),
    StatusPedido.PARCIALMENTE_PAGO: frozenset({StatusPedido.FECHADO}),
    StatusPedido.FECHADO: frozenset(),
    StatusPedido.CANCELADO: frozenset(),
}

TRANSICOES_ITEM: dict[StatusItem, frozenset[StatusItem]] = {
    StatusItem.PENDING: frozenset({StatusItem.SENT, StatusItem.CANCELLED}),
    StatusItem.SENT: frozenset(
        {
            StatusItem.PRODUCING,
            StatusItem.READY,
            StatusItem.CANCELLED,
        }
    ),
    StatusItem.PRODUCING: frozenset({StatusItem.READY, StatusItem.CANCELLED}),
    StatusItem.READY: frozenset({StatusItem.SERVED, StatusItem.CANCELLED}),
    StatusItem.SERVED: frozenset(),
    StatusItem.CANCELLED: frozenset(),
}

# Estados em que o pedido ainda está "vivo" no salão (espelha status='aberto').
ESTADOS_ATIVOS: frozenset[StatusPedido] = frozenset(
    s for s in StatusPedido if s not in (StatusPedido.FECHADO, StatusPedido.CANCELADO)
)


def pode_transicionar(atual: StatusPedido, destino: StatusPedido) -> bool:
    return destino in TRANSICOES_PEDIDO.get(atual, frozenset())


def validar_transicao(atual: StatusPedido, destino: StatusPedido) -> None:
    """Levanta ``InvalidTransition`` se a transição não está no diagrama."""
    if not pode_transicionar(atual, destino):
        raise InvalidTransitionError(f"transição de pedido inválida: {atual.value} -> {destino.value}")


def pode_transicionar_item(atual: StatusItem, destino: StatusItem) -> bool:
    return destino in TRANSICOES_ITEM.get(atual, frozenset())


def validar_transicao_item(atual: StatusItem, destino: StatusItem) -> None:
    if not pode_transicionar_item(atual, destino):
        raise InvalidTransitionError(f"transição de item inválida: {atual.value} -> {destino.value}")


def estado_item(item) -> StatusItem:
    """Deriva o sub-estado do item dos marcadores persistidos.

    ``producing`` é a fase sent→ready sem marcador próprio (a cozinha marca
    ``pronto_em`` ao concluir); por isso a derivação vai de sent direto a ready.
    """
    if getattr(item, "cancelado_em", None):
        return StatusItem.CANCELLED
    if getattr(item, "servido_em", None):
        return StatusItem.SERVED
    if getattr(item, "pronto_em", None):
        return StatusItem.READY
    if getattr(item, "impresso_cozinha", False):
        return StatusItem.SENT
    return StatusItem.PENDING


def proximo_estado_envio(total_itens: int, itens_enviados: int) -> StatusPedido:
    """Estado após um envio à cozinha, conforme quantos itens já foram."""
    if total_itens <= 0 or itens_enviados <= 0:
        return StatusPedido.ABERTO
    if itens_enviados < total_itens:
        return StatusPedido.PARCIAL_ENVIADO
    return StatusPedido.AGUARDANDO_PRODUCAO

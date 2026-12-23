"""Regra de seleção de adicionais de um item do pedido (sem Qt, sem I/O).

O usuário marca/desmarca adicionais num diálogo. Aqui decidimos o que
adicionar e o que remover, para que a QML só dispare a ação.
"""

from __future__ import annotations

from collections.abc import Iterable


def diff_adicionais(
    presentes: Iterable[int],
    marcados: Iterable[int],
    ofertaveis: Iterable[int],
) -> tuple[list[int], list[int]]:
    """Retorna (adicionar, remover) para aplicar a seleção do usuário.

    - ``presentes``: ids de adicionais já no item.
    - ``marcados``: ids que o usuário deixou marcados no diálogo.
    - ``ofertaveis``: ids que o diálogo mostra para o produto.

    Só são tocados os adicionais ofertáveis e os já presentes no item.
    Um adicional presente fora da lista ofertável (ex.: vinculado antes a
    outro grupo) continua no item se o usuário não o desmarcou — e como o
    diálogo o exibe marcado, só sai se for desmarcado explicitamente.
    Adicionais marcados que não são ofertáveis são ignorados.
    """
    presentes_set = set(presentes)
    marcados_set = set(marcados)
    ofertaveis_set = set(ofertaveis)

    # Adicionar: marcado, ofertável e ainda ausente.
    adicionar = sorted((marcados_set & ofertaveis_set) - presentes_set)
    # Remover: presente (o diálogo sempre o exibe) e desmarcado.
    remover = sorted(presentes_set - marcados_set)
    return adicionar, remover

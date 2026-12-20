"""Regra de seleção de adicionais (domínio puro)."""

from src.domain.adicionais import diff_adicionais


def test_marcar_ofertavel_ausente_adiciona():
    assert diff_adicionais(presentes=[], marcados=[1], ofertaveis=[1, 2]) == ([1], [])


def test_desmarcar_presente_remove():
    assert diff_adicionais(presentes=[1], marcados=[], ofertaveis=[1]) == ([], [1])


def test_manter_marcado_ja_presente_nao_mexe():
    assert diff_adicionais(presentes=[1], marcados=[1], ofertaveis=[1]) == ([], [])


def test_marcado_nao_ofertavel_e_ignorado():
    # id 9 não é ofertável para este produto: não entra no item.
    assert diff_adicionais(presentes=[], marcados=[9], ofertaveis=[1]) == ([], [])


def test_presente_fora_da_lista_ofertavel_so_sai_se_desmarcado():
    # id 7 já estava no item mas não é mais ofertável; o diálogo o exibe marcado.
    assert diff_adicionais(presentes=[7], marcados=[7], ofertaveis=[1]) == ([], [])
    assert diff_adicionais(presentes=[7], marcados=[], ofertaveis=[1]) == ([], [7])


def test_combinacao_adiciona_e_remove_ao_mesmo_tempo():
    adicionar, remover = diff_adicionais(presentes=[1, 3], marcados=[2, 3], ofertaveis=[1, 2, 3])
    assert adicionar == [2]
    assert remover == [1]


def test_resultado_ordenado_e_sem_duplicatas():
    adicionar, remover = diff_adicionais(presentes=[5, 4], marcados=[], ofertaveis=[3, 2, 1])
    assert adicionar == []
    assert remover == [4, 5]
    adicionar, _ = diff_adicionais(presentes=[], marcados=[3, 1, 3], ofertaveis=[1, 3])
    assert adicionar == [1, 3]

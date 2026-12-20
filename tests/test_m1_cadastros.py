"""Gate M1: matriz de permissões completa, grade/foto/grupos, seed demo, bar."""

from __future__ import annotations

import pytest

from src import config
from src.db import database, seed
from src.db.repos import permissoes as permissoes_repo
from src.db.repos import produtos as produtos_repo
from src.domain import seguranca as seg
from src.domain.erros import RegraDeNegocioError, ValidationError
from src.services import foto_service, printer_service


@pytest.fixture()
def conn(tmp_path, monkeypatch):
    monkeypatch.setenv("KPDV_DATA_DIR", str(tmp_path))
    c = database.connect(tmp_path / "m1.db")
    database.migrate(c)
    yield c
    c.close()


def _produto(conn, nome="Pizza Teste", preco=3990, categoria=None):
    cat = categoria or produtos_repo.criar_categoria(conn, "Pizzas", 1, "cozinha")
    pid = produtos_repo.criar_produto(conn, cat, nome, preco, "21069090", "102", codigo_interno=f"SKU-{nome}")
    return produtos_repo.obter_produto(conn, pid)


# ---------- Matriz completa (gate: ação sem permissão bloqueada no serviço) ----------


def test_matriz_dominio_todas_as_acoes():
    """Toda ação do catálogo é conhecida e admin pode tudo; garcom é restrito."""
    for acao in seg.PERMISSAO_CATALOGO.values():
        assert acao in seg.PERMISSOES, acao
    for acao, papeis in seg.PERMISSOES.items():
        seg.exigir_papel(acao, "admin")  # admin nunca é barrado
        assert "admin" in papeis
    # Ações sensíveis fora do alcance do garçom
    for acao in ("desconto_grande", "fechar_comanda", "emitir_nfce", "sangria", "cancelar_nfce", "config_fiscal"):
        with pytest.raises(RegraDeNegocioError):
            seg.exigir_papel(acao, "garcom")
    seg.exigir_papel("lancar_item", "garcom")
    seg.exigir_papel("desconto_pequeno", "garcom")


def test_matriz_banco_prevalece(conn):
    seg.exigir_papel("desconto_pequeno", "garcom", conn)  # seed da 016 permite
    permissoes_repo.definir_permissao(conn, "sale.discount.item", "garcom", False)
    with pytest.raises(RegraDeNegocioError):
        seg.exigir_papel("desconto_pequeno", "garcom", conn)
    # Sem conn, vale a matriz hardcoded (garcom pode desconto pequeno)
    seg.exigir_papel("desconto_pequeno", "garcom")
    permissoes_repo.definir_permissao(conn, "sale.discount.item", "garcom", True)
    seg.exigir_papel("desconto_pequeno", "garcom", conn)


def test_matriz_listar_e_definir_invalido(conn):
    matriz = permissoes_repo.listar_matriz(conn)
    chaves = {m["chave"] for m in matriz}
    assert chaves == set(seg.PERMISSAO_CATALOGO)
    linha = next(m for m in matriz if m["chave"] == "admin.users")
    assert linha["papeis"]["admin"] is True
    assert linha["papeis"]["garcom"] is False
    with pytest.raises(ValidationError):
        permissoes_repo.definir_permissao(conn, "nao.existe", "admin", True)


def test_pin_bloqueio_progressivo():
    from datetime import datetime, timedelta

    t = seg.TentativasLogin()
    agora = datetime(2026, 12, 19, 12, 0, 0)
    for _ in range(5):
        t.registrar_falha(agora)
    assert t.esta_bloqueado(agora)
    assert not t.esta_bloqueado(agora + timedelta(minutes=1, seconds=1))
    t.registrar_falha(agora + timedelta(minutes=2))  # 6ª falha -> 2 min
    assert t.esta_bloqueado(agora + timedelta(minutes=3, seconds=30))
    t.registrar_sucesso()
    assert t.contador == 0 and not t.esta_bloqueado(agora)


def test_hash_argon2id_quando_disponivel():
    pytest.importorskip("argon2")
    h = seg.hash_senha("minhasenha")
    assert h.startswith("argon2id$")
    assert seg.verificar_senha("minhasenha", h) is True
    assert seg.verificar_senha("errada", h) is False


# ---------- Grade de preço (F-038) ----------


def test_grade_preco_definir_e_resolver(conn):
    p = _produto(conn)
    produtos_repo.definir_grade_preco(conn, p.id, '{"P": 2990, "M": 3990, "G": 4990}')
    p = produtos_repo.obter_produto(conn, p.id)
    assert produtos_repo.preco_da_grade(p, "P") == 2990
    assert produtos_repo.preco_da_grade(p, "G") == 4990
    assert produtos_repo.preco_da_grade(p, None) == 3990  # sem chave: preço base
    with pytest.raises(RegraDeNegocioError):
        produtos_repo.preco_da_grade(p, "GG")
    with pytest.raises(RegraDeNegocioError):
        produtos_repo.definir_grade_preco(conn, p.id, '{"P": -10}')
    with pytest.raises(RegraDeNegocioError):
        produtos_repo.definir_grade_preco(conn, p.id, "não-é-json")
    produtos_repo.definir_grade_preco(conn, p.id, "")
    p = produtos_repo.obter_produto(conn, p.id)
    assert p.preco_grade_json is None


# ---------- Grupos de modificadores (F-039) ----------


def test_grupos_min_max_e_vinculo(conn):
    p = _produto(conn)
    g_obrig = produtos_repo.criar_grupo_modificador(conn, "Ponto da carne", 1, 1, 0)
    g_extra = produtos_repo.criar_grupo_modificador(conn, "Adicionais", 0, 9, 0)
    with pytest.raises(RegraDeNegocioError):
        produtos_repo.criar_grupo_modificador(conn, "Inválido", 3, 1, 0)  # min > max
    for nome in ("Ao ponto", "Bem passado"):
        adv = produtos_repo.criar_adicional(conn, nome, 0)
        produtos_repo.atribuir_adicional_grupo(conn, adv, g_obrig)
    adv_q = produtos_repo.criar_adicional(conn, "Queijo extra", 300)
    produtos_repo.atribuir_adicional_grupo(conn, adv_q, g_extra)
    produtos_repo.vincular_grupo_produto(conn, p.id, g_obrig, 0)
    produtos_repo.vincular_grupo_produto(conn, p.id, g_extra, 1)
    grupos = produtos_repo.listar_grupos_do_produto(conn, p.id)
    assert [g["nome"] for g in grupos] == ["Ponto da carne", "Adicionais"]
    assert grupos[0]["minSelect"] == 1
    assert len(grupos[0]["adicionais"]) == 2


def test_listar_adicionais_expoe_grupo_e_uniao_com_categoria(conn):
    p = _produto(conn)
    grupo = produtos_repo.criar_grupo_modificador(conn, "Ponto", 1, 1, 0)
    outro_grupo = produtos_repo.criar_grupo_modificador(conn, "Molho", 0, 9, 0)
    adv_grupo = produtos_repo.criar_adicional(conn, "Ao ponto", 0)
    produtos_repo.atribuir_adicional_grupo(conn, adv_grupo, grupo)
    adv_cat = produtos_repo.criar_adicional(conn, "Queijo cat", 300, categoria_id=p.categoria_id)
    produtos_repo.criar_adicional(conn, "Global", 100)
    adv_outro = produtos_repo.criar_adicional(conn, "Molho alho", 150, categoria_id=p.categoria_id)
    produtos_repo.atribuir_adicional_grupo(conn, adv_outro, outro_grupo)
    produtos_repo.vincular_grupo_produto(conn, p.id, grupo)

    por_id = {a.id: a for a in produtos_repo.listar_adicionais(conn)}
    assert por_id[adv_grupo].grupo_id == grupo
    assert por_id[adv_cat].grupo_id is None

    ofertados = produtos_repo.listar_adicionais_do_produto(conn, p.id)
    nomes = [a.nome for a in ofertados]
    # Grupo primeiro; categoria/global sem grupo somam; grupo não vinculado não
    assert nomes[0] == "Ao ponto"
    assert set(nomes) == {"Ao ponto", "Queijo cat", "Global"}


def test_grupo_obrigatorio_limite_opcoes(conn):
    p = _produto(conn, nome="Burger da Casa")
    g1 = produtos_repo.criar_grupo_modificador(conn, "Ponto", 1, 1, 0)
    g2 = produtos_repo.criar_grupo_modificador(conn, "Molho", 1, 1, 0)
    for i in range(4):
        adv = produtos_repo.criar_adicional(conn, f"Ponto {i}", 0)
        produtos_repo.atribuir_adicional_grupo(conn, adv, g1)
    produtos_repo.vincular_grupo_produto(conn, p.id, g1)
    for i in range(3):
        adv = produtos_repo.criar_adicional(conn, f"Molho {i}", 0)
        produtos_repo.atribuir_adicional_grupo(conn, adv, g2)  # 4+3=7 > 6 ao vincular? não: ainda sem vínculo
    with pytest.raises(RegraDeNegocioError):
        produtos_repo.vincular_grupo_produto(conn, p.id, g2)
    # Vínculo não pode ter ficado gravado (rollback da transação)
    assert [g["nome"] for g in produtos_repo.listar_grupos_do_produto(conn, p.id)] == ["Ponto"]


# ---------- Foto (F-035) ----------


def test_foto_produto_redimensiona(conn, tmp_path):
    Image = pytest.importorskip("PIL.Image")
    origem = tmp_path / "foto.png"
    Image.new("RGB", (1200, 800), (200, 50, 50)).save(origem)
    p = _produto(conn, nome="Pizza Foto")
    relativo = foto_service.salvar_foto_produto(conn, p.id, origem)
    destino = config.data_dir() / relativo
    assert destino.exists()
    with Image.open(destino) as img:
        assert img.format == "WEBP"
        assert max(img.size) <= 512
    p2 = produtos_repo.obter_produto(conn, p.id)
    assert p2.foto_path == relativo
    assert foto_service.caminho_foto(p2) == destino


# ---------- Seed demo (cardápio completo) ----------


def test_seed_demo_cardapio(conn):
    seed.seed_cardapio_demo(conn)
    seed.seed_cardapio_demo(conn)  # idempotente
    cats = produtos_repo.listar_categorias(conn)
    assert {c.nome for c in cats} >= {"Pizzas", "Lanches", "Bebidas", "Sobremesas"}
    encontrados = produtos_repo.buscar_produtos(conn, "pizza")
    assert len(encontrados) == 2
    margherita = next(p for p in encontrados if "Margherita" in p.nome)
    assert produtos_repo.preco_da_grade(margherita, "G") == 4990
    burger = next(p for p in produtos_repo.listar_produtos(conn) if p.nome == "X-Burguer")
    grupos_burger = produtos_repo.listar_grupos_do_produto(conn, burger.id)
    obrigatorios = [g for g in grupos_burger if g["minSelect"] >= 1]
    assert len(grupos_burger) == 2 and len(obrigatorios) == 1


# ---------- Estação bar com fallback (C-3) ----------


def test_bar_fallback_para_cozinha(conn):
    from src.db.repos import config_emitente as cfg_repo

    cfg = cfg_repo.obter(conn)
    cfg.impressora_cozinha_tipo = "tcp"
    cfg.impressora_cozinha_destino = "10.0.0.9:9100"
    cfg.impressora_bar_destino = None
    cfg_repo.salvar(conn, cfg)
    transporte = printer_service.transporte_por_setor(conn, "bar")
    assert transporte.host == "10.0.0.9"
    cfg.impressora_bar_tipo = "tcp"
    cfg.impressora_bar_destino = "10.0.0.20:9100"
    cfg_repo.salvar(conn, cfg)
    transporte = printer_service.transporte_por_setor(conn, "bar")
    assert transporte.host == "10.0.0.20"

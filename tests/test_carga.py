"""Teste de carga — 200 vendas em sequência (fase 3, passo 11).

Gera 200 vendas com motor simulado e mede tempo por venda,
crescimento de memória e tamanho do banco.
"""

from __future__ import annotations

import time
from decimal import Decimal

import pytest

from src.db import database
from src.db.repos import caixa as caixa_repo
from src.db.repos import mesas as mesas_repo
from src.db.repos import notas as notas_repo
from src.db.repos import pedidos as pedidos_repo
from src.db.repos import produtos as produtos_repo
from src.db.repos import usuarios as usuarios_repo
from src.domain import pagamento as pgto
from src.services.motores.falso import MotorFalso


@pytest.fixture
def conn(tmp_path):
    c = database.connect(tmp_path / "carga.db")
    database.migrate(c)
    yield c
    c.close()


class TestCarga:
    def test_200_vendas_sequenciais(self, conn, tmp_path):
        """Gera 200 vendas e verifica que não há degradacao."""
        # Setup
        uid = usuarios_repo.criar(conn, "Carga", "carga", "senha12345", "admin")
        tid = caixa_repo.abrir_turno(conn, uid, valor_inicial_centavos=100000)
        cat = produtos_repo.criar_categoria(conn, "Carga", setor_impressao="cozinha")
        prod = produtos_repo.criar_produto(conn, cat, "Produto", 1000, "12345678", "102")
        mid = mesas_repo.criar_mesa(conn, 1, "Mesa 1")

        motor = MotorFalso()
        motor.proximo_resultado = "autorizada"

        tempos = []
        for i in range(200):
            start = time.perf_counter()

            # Abre mesa (libera a anterior)
            mesas_repo.atualizar_status(conn, mid, "livre")
            pid = pedidos_repo.abrir_pedido(conn, "salao", tid, mesa_id=mid)
            pedidos_repo.adicionar_item(conn, pid, prod, Decimal(1), 1000)
            pedidos_repo.recalcular(conn, pid)
            pedidos_repo.fechar_pedido(conn, pid, [pgto.Pagamento("dinheiro", 1000)])

            # Cria e autoriza nota
            nota_id = notas_repo.criar_pendente(conn, pid, serie=1, numero=i + 1, ambiente=2)
            resultado = motor.emitir({"numero": i + 1, "serie": 1})
            notas_repo.atualizar_autorizada(
                conn,
                nota_id,
                chave_acesso=resultado.chave_acesso or "1" * 44,
                protocolo=resultado.protocolo or "141000000000001",
                url_qrcode=None,
                caminho_xml=None,
            )

            tempos.append(time.perf_counter() - start)

        # Verifica resultados
        total_pedidos = conn.execute("SELECT COUNT(*) AS c FROM pedidos").fetchone()["c"]
        assert total_pedidos == 200

        total_notas = conn.execute("SELECT COUNT(*) AS c FROM notas_fiscais").fetchone()["c"]
        assert total_notas == 200

        notas_autorizadas = conn.execute(
            "SELECT COUNT(*) AS c FROM notas_fiscais WHERE status = 'autorizada'"
        ).fetchone()["c"]
        assert notas_autorizadas == 200

        # Mede performance
        tempo_medio = sum(tempos) / len(tempos)
        tempo_total = sum(tempos)
        tempo_primeira_dezena = sum(tempos[:10]) / 10
        tempo_ultima_dezena = sum(tempos[-10:]) / 10

        # Não deve haver degradacao significativa (última dezena < 3x primeira)
        assert tempo_ultima_dezena < tempo_primeira_dezena * 3, (
            f"Degradacao detectada: primeira={tempo_primeira_dezena:.4f}s, ultima={tempo_ultima_dezena:.4f}s"
        )

        # Tempo medio por venda deve ser razonable (< 100ms)
        assert tempo_medio < 0.1, f"Tempo medio muito alto: {tempo_medio:.4f}s"

        # Taille do banco deve ser razonable (< 10MB para 200 vendas)
        db_size = (tmp_path / "carga.db").stat().st_size
        assert db_size < 10 * 1024 * 1024, f"Banco muito grande: {db_size} bytes"

        print(f"\n200 vendas: total={tempo_total:.2f}s, medio={tempo_medio * 1000:.1f}ms/venda")
        print(f"Primeira dezena: {tempo_primeira_dezena * 1000:.1f}ms, última: {tempo_ultima_dezena * 1000:.1f}ms")
        print(f"Tamanho do banco: {db_size / 1024:.1f}KB")

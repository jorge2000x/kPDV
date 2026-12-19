"""Testes da Fase 2 — robustez da fila de impressão e permissões."""

from __future__ import annotations

from datetime import datetime, timedelta

import pytest

from src.db import database
from src.db.repos import fila_impressao as fila_repo


@pytest.fixture
def conn():
    c = database.connect(":memory:")
    database.migrate(c)
    yield c
    c.close()


class TestReservaJob:
    def test_reservar_job_pendente(self, conn):
        job_id = fila_repo.enfileirar(conn, "caixa", b"teste")
        assert fila_repo.reservar_job(conn, job_id) is True
        job = conn.execute("SELECT status FROM fila_impressao WHERE id = ?", (job_id,)).fetchone()
        assert job["status"] == "enviando"

    def test_reservar_job_ja_reservado_falha(self, conn):
        job_id = fila_repo.enfileirar(conn, "caixa", b"teste")
        assert fila_repo.reservar_job(conn, job_id) is True
        # Segunda reserva falha
        assert fila_repo.reservar_job(conn, job_id) is False

    def test_reservar_job_impresso_falha(self, conn):
        job_id = fila_repo.enfileirar(conn, "caixa", b"teste")
        fila_repo.marcar_impresso(conn, job_id)
        assert fila_repo.reservar_job(conn, job_id) is False

    def test_recuperar_enviando_antigo(self, conn):
        job_id = fila_repo.enfileirar(conn, "caixa", b"teste")
        fila_repo.reservar_job(conn, job_id)
        # Simula job travado ha 10 minutos
        antigo = (datetime.now() - timedelta(minutes=10)).strftime("%Y-%m-%d %H:%M:%S")
        conn.execute("UPDATE fila_impressao SET reservado_em = ? WHERE id = ?", (antigo, job_id))
        recuperados = fila_repo.recuperar_enviando(conn, limite_minutos=5)
        assert recuperados == 1
        job = conn.execute("SELECT status FROM fila_impressao WHERE id = ?", (job_id,)).fetchone()
        assert job["status"] == "pendente"

    def test_recuperar_enviando_recente_nao_pega(self, conn):
        job_id = fila_repo.enfileirar(conn, "caixa", b"teste")
        fila_repo.reservar_job(conn, job_id)
        # Job recem reservado (agora) — nao deve ser recuperado
        recuperados = fila_repo.recuperar_enviando(conn, limite_minutos=5)
        assert recuperados == 0


class TestBackoff:
    def test_backoff_primeira_falha(self, conn):
        job_id = fila_repo.enfileirar(conn, "caixa", b"teste")
        fila_repo.registrar_erro(conn, job_id, "erro teste")
        job = conn.execute(
            "SELECT tentativas, proxima_tentativa_em FROM fila_impressao WHERE id = ?", (job_id,)
        ).fetchone()
        assert job["tentativas"] == 1
        assert job["proxima_tentativa_em"] is not None

    def test_backoff_esgota_tentativas(self, conn):
        job_id = fila_repo.enfileirar(conn, "caixa", b"teste")
        for _ in range(fila_repo.MAX_TENTativas):
            fila_repo.registrar_erro(conn, job_id, "erro")
        job = conn.execute("SELECT status FROM fila_impressao WHERE id = ?", (job_id,)).fetchone()
        assert job["status"] == "erro"
        # Job esgotado nao aparece em jobs_prontos
        prontos = fila_repo.jobs_prontos(conn, "caixa")
        assert len(prontos) == 0

    def test_jobs_prontos_respeita_backoff(self, conn):
        job_id = fila_repo.enfileirar(conn, "caixa", b"teste")
        fila_repo.registrar_erro(conn, job_id, "erro")
        # Job com backoff futuro nao aparece
        prontos = fila_repo.jobs_prontos(conn, "caixa")
        assert len(prontos) == 0
        # Forward no tempo — job aparece
        futuro = (datetime.now() + timedelta(seconds=10)).strftime("%Y-%m-%d %H:%M:%S")
        conn.execute("UPDATE fila_impressao SET proxima_tentativa_em = ? WHERE id = ?", (futuro, job_id))
        # Ainda no futuro — nao aparece
        assert len(fila_repo.jobs_prontos(conn, "caixa")) == 0
        # No passado — aparece
        passado = (datetime.now() - timedelta(seconds=10)).strftime("%Y-%m-%d %H:%M:%S")
        conn.execute("UPDATE fila_impressao SET proxima_tentativa_em = ? WHERE id = ?", (passado, job_id))
        assert len(fila_repo.jobs_prontos(conn, "caixa")) == 1


class TestContarPendentes:
    def test_contar_inclui_enviando(self, conn):
        job_id = fila_repo.enfileirar(conn, "caixa", b"teste")
        assert fila_repo.contar_pendentes(conn) == 1
        fila_repo.reservar_job(conn, job_id)
        # 'enviando' conta como pendente
        assert fila_repo.contar_pendentes(conn) == 1
        fila_repo.marcar_impresso(conn, job_id)
        assert fila_repo.contar_pendentes(conn) == 0

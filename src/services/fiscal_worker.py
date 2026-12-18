"""Workers (QRunnable) para emissão e reenvio de contingência. Plano: docs/plans/08 e 09.

Regra: o worker NÃO toca em objetos da UI; devolve o resultado por sinais (QObject auxiliar)
e grava o estado fiscal no SQLite com uma conexão própria (uma conexão por thread).
"""

from __future__ import annotations

# TODO(08/09): EmitirNfceWorker, ReenviarContingenciaWorker, CancelarNfceWorker

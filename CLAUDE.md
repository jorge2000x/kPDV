# kPDV — convenções do projeto

PDV de restaurante 100% local (Linux) com NFC-e. Plano geral em `docs/PLANO_GERAL.md`; sub-planos de implementação em `docs/plans/` (comece por `00-indice.md`).

## Regras
- **Dinheiro sempre em centavos (`int`)**. Use `src/domain/dinheiro.py` para multiplicar/arredondar (Decimal, `ROUND_HALF_UP`). Nunca `float` em valores monetários.
- **Lógica de negócio fora do Qt**: cálculo de totais, troco, rateio, validações ficam em `src/domain/` e `src/db/repos/` (testáveis sem PySide6). `models/` e `controllers/` só adaptam para QML.
- **QML só renderiza** e dispara slots; nada de regra de negócio em QML.
- **Nada de I/O lento na thread da UI**: SEFAZ e impressão rodam em `QRunnable`/`QThreadPool`.
- **SQLite**: conexão via `src/db/database.py` (WAL, `foreign_keys=ON`); transações explícitas com `BEGIN IMMEDIATE`. Mudanças de schema = nova migração `NNN_nome.sql`, nunca editar migrações já aplicadas.
- **Não instalar PySide6 via pip** por cima do Kirigami do sistema (versões de Qt diferentes). Use pacotes da distro ou `venv --system-site-packages`.
- Segredos (senha do A1, CSC) nunca em log; senha do A1 vai para o keyring do sistema.
- Nomes de domínio em português (como no schema); comentários e docs em PT-BR.

## Comandos
- Testes (sem Qt): `pytest`
- Rodar: `python -m src.main` (na raiz do repo)
- Checar ambiente: `python scripts/check_env.py`

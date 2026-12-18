# 02 — Banco de dados e repositórios

**Objetivo:** camada SQLite confiável (WAL, migrações, transações) e repositórios sem Qt.
**Depende de:** 01 · **Fase:** 1 · **Estado:** `database.py`, `001_initial.sql`, `002_complementos.sql` e testes prontos; falta `repos/`.

## Arquivos
`src/db/database.py` (pronto), `src/db/migrations/*.sql`, `src/db/repos/*.py` (novos), `tests/test_db.py`, `tests/test_repos_*.py`.

## Contrato já implementado (`database.py`)
- `connect(path)` → PRAGMAs obrigatórios, `row_factory=Row`, autocommit (`isolation_level=None`).
- `transaction(conn)` → `BEGIN IMMEDIATE` / `COMMIT` / `ROLLBACK` automático.
- `migrate(conn)` → aplica `NNN_nome.sql` pendentes, cada uma atômica, registrando em `schema_migrations`.
- `backup(conn, destino)` → API `.backup` do SQLite.

## Passos (repositórios)
Cada repositório é um módulo de funções `def x(conn, ...)`; retorna `dict`/`dataclass`, nunca `Row` solto para a UI.

1. `config_emitente.py`: `obter(conn)`, `salvar(conn, dados)` (upsert com `id=1`), `reservar_proximo_numero_nfce(conn) -> (serie, numero)`.
   - **Reserva atômica:** dentro de `transaction`, `SELECT proximo_numero_nfce`, `UPDATE ... SET proximo_numero_nfce = proximo_numero_nfce + 1`. O número só é "consumido" de fato quando a nota é gravada na mesma transação; se a emissão falhar antes de gravar, o número volta (rollback) — evita buracos e inutilizações desnecessárias.
2. `parametros.py`: `obter(conn, chave, padrao)`, `obter_int`, `definir`.
3. `usuarios.py`: `criar`, `autenticar(login, senha)`, `listar`, `desativar`. Hash com `hashlib.scrypt` (sal por usuário, formato `scrypt$n$r$p$salt$hash`); nada de MD5/SHA simples. Criar admin inicial no primeiro start (assistente do plano 12).
4. `produtos.py` (ver plano 03), `mesas.py`, `pedidos.py` (plano 05), `caixa.py` (plano 06), `notas.py` (08/09), `fila_impressao.py` (07).
5. Convenção de erro: exceções de domínio (`class RegraDeNegocioError(Exception)`) em `src/domain/erros.py`; repositórios não engolem `sqlite3.IntegrityError` — traduzem para mensagens úteis ("Código interno já existe").

## Regras de transação
- Operações que mexem em mais de uma tabela (fechar comanda = pedido + pagamentos + mesa + nota) usam **uma** `transaction`.
- Chamadas lentas (SEFAZ, impressora) **nunca** ficam dentro de transação aberta (segura o lock de escrita). Padrão: gravar `pendente` → commit → chamar SEFAZ → nova transação com o resultado.
- Workers abrem a própria conexão (`connect(path)`); WAL permite leitura concorrente com uma escrita.

## Migrações — como evoluir
- Novo arquivo `003_xxx.sql`; nunca editar as aplicadas.
- `ALTER TABLE ... ADD COLUMN` é seguro; mudar/remover coluna exige recriar a tabela (`CREATE new → INSERT SELECT → DROP → RENAME`) dentro da migração, com `PRAGMA foreign_keys` tratado com cuidado (não dá para alterar dentro da transação — preferir `ADD COLUMN`).
- Antes de aplicar migração em produção, `migrate()` deve fazer backup automático do `pdv.db` (adicionar: se houver migrações pendentes e o banco não for novo, chamar `backup()` para `backup/pre-migracao-AAAAMMDD.db`).

## Critérios de aceite
- Todos os repositórios com testes usando banco temporário (`tmp_path`).
- Teste de concorrência: 2 threads gravando pedidos simultaneamente sem `database is locked` (graças a `busy_timeout` + `BEGIN IMMEDIATE`).
- `reservar_proximo_numero_nfce` chamado por 20 threads gera 20 números distintos e sequenciais.

## Riscos
- `REAL` em `quantidade`: usar `Decimal(str(x))` nos cálculos (`dinheiro.multiplicar_centavos`).
- Banco em disco lento/pendrive: WAL cria `-wal`/`-shm`; backup deve usar a API `.backup`, nunca copiar só o `.db`.

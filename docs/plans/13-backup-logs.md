# 13 — Backup e logs

**Objetivo:** nunca perder vendas nem XMLs (guarda mínima de 5 anos) e ter diagnóstico sem vazar segredos.
**Depende de:** 02 · **Fase:** 6 · **Estado:** `database.backup()` pronto; `backup_service.py` é stub.

## Arquivos
`src/services/backup_service.py`, `src/services/logging_config.py` (novo), `src/services/exportacao_xml.py` (novo), `tests/test_backup_service.py`, `tests/test_exportacao_xml.py`.

## 1. Backup (`backup_service.py`)
1. `backup_db(conn) -> Path`: usa `database.backup` → `backup/pdv-AAAAMMDD-HHMMSS.db` (0600).
2. `copiar_xmls_novos(destino)`: copia XMLs de `xml/` ainda não presentes no destino (compara nome+tamanho; XML fiscal é imutável, então basta nome). Sem `rsync` obrigatório; usar `shutil.copy2`.
3. **Snapshot por turno:** disparado no fechamento do caixa (plano 06) → `backup/` local **e** cópia para o **segundo destino** (pendrive montado, pasta de rede/Samba, ou `rsync` por SSH) configurado em `parametros.backup_destino_secundario`. Falha no destino secundário **não** impede fechar o caixa: gera aviso persistente ("último backup externo: há 3 dias").
4. **Rotação:** manter últimos 7 diários + 4 semanais + 12 mensais em `backup/`; apagar o restante. Nunca apagar XMLs (prazo legal).
5. **Verificação:** após cada backup, abrir a cópia e rodar `PRAGMA integrity_check` (deve retornar `ok`); registrar resultado em log.
6. **Restauração** (`restaurar(arquivo)`): com o app fechado/em modo manutenção, validar integridade, guardar o banco atual como `pdv.antes-restore.db`, substituir, reaplicar `migrate()`. Teste de ponta a ponta em pasta limpa (item do checklist de go-live).
7. **Criptografia opcional** do backup externo (`age`/`gpg` ou `zip` com senha) — por conter CSC e dados fiscais; decidir com o dono.
8. **Agendamento:** `QTimer` diário em horário ocioso (ex.: 04:00) além do gatilho de fechamento de turno.
9. **Exportação para o contador** (`exportacao_xml.py`): `exportar_mes(ano_mes) -> .zip` com os XMLs autorizados e cancelados do mês + um `resumo.csv` (número, chave, valor, status, data). Botão na `NotasPage`.

## 2. Logs (`logging_config.py`)
- `RotatingFileHandler` em `log_dir()/kpdv.log` (ex.: 5 MB × 5 arquivos), formato `%(asctime)s %(levelname)s %(name)s: %(message)s`, nível via `KPDV_LOG_LEVEL`.
- **Filtro de segredos:** `logging.Filter` que mascara `senha`, `csc`, `token`, caminho do PFX e trechos de XML com dados do consumidor; teste que garante a máscara.
- Logar: início/fim do app, versão de migração, emissão (número, status, cStat) — **sem** payload completo; impressão (destino, resultado); contingência (entrada/saída); backups (resultado).
- `sys.excepthook` + `threading.excepthook` para registrar exceções não tratadas e mostrar um aviso amigável.
- Tela "Diagnóstico" (admin): últimas linhas do log + botão "Gerar pacote de suporte" (log + versões + `check_env`, sem banco/certificado).

## Critérios de aceite
- Backup com o app em uso gera cópia que abre e passa em `integrity_check`.
- Restaurar o backup em pasta limpa reproduz pedidos, notas e caminhos de XML.
- Pendrive ausente: caixa fecha normalmente e o aviso aparece.
- Nenhuma senha/CSC em `kpdv.log` (teste automatizado com valores sentinela).

## Riscos
- Copiar só `pdv.db` com WAL ativo pode perder transações → sempre usar a API de backup.
- Disco cheio: checar espaço livre antes do backup e alertar abaixo de um limite.
- Backup no mesmo disco não protege contra falha do disco: o destino secundário é parte do requisito, não luxo.

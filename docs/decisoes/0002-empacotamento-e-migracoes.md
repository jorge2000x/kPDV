# 0002 — Empacotamento (Kirigami/PyInstaller) e migrações SQL próprias

**Data:** 2026-12-19 · **Status:** aceita (revisar após o spike em máquina limpa)

## Decisão
1. **Empacotamento:** o artefato oficial é gerado por PyInstaller (`packaging/build.py`, job `build` do CI em cada tag `v*`), com `--collect-all PySide6` e cópia best-effort dos módulos QML do Kirigami da distro para `_internal/qml/`. No Linux-alvo (distro com KDE Frameworks 6), o Kirigami do sistema continua sendo a fonte em desenvolvimento; o bundle carrega o que encontrar.
2. **Windows:** o wheel do PySide6 não traz `org.kde.kirigami`. Até validar o bundle do Kirigami (binários KF6) em máquina limpa, o job Windows roda não-bloqueante e o suporte oficial a Windows fica no **plano B**: portar as telas para Qt Quick Controls 2 com tema estilo Kirigami (já é o fallback previsto no plano M0/S-3). Nenhuma tela nova deve depender de API exclusiva do Kirigami além de `ApplicationWindow`/`PageRow`/`Dialog`/`InlineMessage`.
3. **Migrações:** SQL versionado próprio (`src/db/migrations/NNN_nome.sql` + tabela `schema_migrations`), **sem Alembic**. Já estava em uso desde o M0 com idempotência comprovada pelos testes; trocar agora pelo Alembic custaria reescrever 15 migrações sem ganho funcional. Banco existente recebe backup automático `backup/pre-migration-<timestamp>.db` antes de qualquer migração pendente.

## Motivos
- O app roda 100% local no Linux de caixa (premissa do projeto); Kirigami de distro é a realidade do alvo, não o wheel.
- PyInstaller já resolve plugins Qt/QML do wheel; o único buraco conhecido é o Kirigami, isolado por este ADR.
- Migrações SQL são auditáveis por quem mantém o PDV e funcionam igual em teste (`:memory:`) e produção.

## Consequências / pendências
1. Spike S-3 só fecha com o teste em máquina limpa (sem Qt/KDE instalados): instalar o artefato da tag, abrir, navegar. Repetir no Windows; se o Kirigami empacotado não renderizar lá, executar o plano B antes do M1.
2. Ícone do executável e instalador final (`.deb`/`.rpm`/NSIS) ficam para o plano de distribuição; o artefato do CI é o bundle cru.
3. i18n: infraestrutura pronta (`qsTr()` + `QTranslator` opcional em `src/translations/`), mas o retrofit completo via `qsTrId()` nas páginas é tarefa separada — textos fora do shell principal ainda estão literais em PT-BR.

## Alternativas consideradas
| Opção | Por que não agora |
|---|---|
| AppImage/desktop empacotado só via distro (pacote `.deb` com dependências do sistema) | Boa para Linux, mas não gera artefato único por tag nem cobre o spike multiplataforma do M0 |
| Alembic | Reescrita sem ganho; o mecanismo atual já é idempotente e testado |
| PySide6 via pip em dev local | Proibido pelo `CLAUDE.md` (conflito com o Qt da distro/Kirigami); no CI é aceitável porque não há Qt de sistema |

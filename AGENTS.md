# kPDV 2: instruções para agentes

PDV de restaurante local (Linux), com NFC-e e impressora térmica. Reescrita do zero.

## Leia nesta ordem
1. `docs/DECISOES.md`  2. `docs/ESPEC.md`  3. `docs/CONTRATOS.md` e `docs/schema.sql`
4. `docs/plano/00-indice.md` e o arquivo da sua tarefa

## Regras que não se negociam
- Camadas: `ui/qml` → `ui` → `dominio` ← `infra`. `dominio` não importa Qt, sqlite3 nem `infra`. QML não calcula nem valida.
- Dinheiro em centavos `int`, quantidade em milésimos `int`. `float` é proibido nesses valores.
- Uma ação do usuário = uma transação `BEGIN IMMEDIATE`. SEFAZ e impressora nunca na thread da UI.
- Ação da UI devolve sucesso ou erro com mensagem em PT-BR. A tela só avança em caso de sucesso.
- Função só aparece na tela quando funciona de ponta a ponta. Sem botão decorativo, sem `TODO` visível.
- Senha do certificado só no chaveiro. Nunca em log, teste, commit ou mensagem.
- PySide6 e Kirigami vêm do sistema (ou `venv --system-site-packages`), nunca do pip.
- Migração aplicada não se edita; crie a próxima.
- Não copie código do kPDV antigo (branch `vibe/repos-base-06863c`). Consulte só quando a tarefa mandar.
- Nomes de domínio e comentários em PT-BR.

## Armadilhas de QML/PySide já pagas no projeto antigo
- Nunca instale `eventFilter` na aplicação inteira: o processo aborta durante a carga do Kirigami.
- `Kirigami.Card` não tem `onClicked`: use `MouseArea` dentro do `contentItem`.
- Não ponha um Layout direto como `contentItem` de card: envolva em `Item` com tamanho implícito.
- Propriedades anexadas levam o prefixo do import: `QQC2.ToolTip.text`, `QQC2.ScrollBar.vertical`.
- `FormComboBoxDelegate` usa `text`; `FormTextFieldDelegate` usa `label`.
- Chamar método Python num binding não cria dependência: leia também uma propriedade com `notify`.
- `Kirigami.Dialog` fecha no OK: desabilite o OK enquanto a entrada for inválida.
- Botão com ícone e texto "+"/"−" mostra o símbolo duas vezes: use `display: IconOnly`.
- Tema: defina `QT_QUICK_CONTROLS_STYLE=org.kde.desktop` antes de criar a aplicação.

## Fluxo de trabalho
1. Pegue uma tarefa cujas dependências estão marcadas no índice. Uma tarefa por agente.
2. Branch `tarefa/<ID>` a partir de `v2`. Altere só os arquivos da tarefa.
3. Escreva primeiro os testes nomeados na tarefa, depois o código.
4. Rode `ruff check . && ruff format --check . && mypy kpdv/dominio kpdv/infra && pytest`.
5. Abra PR para `v2` com: o que mudou, saída dos comandos, capturas (se houver tela) e o que NÃO foi verificado.
6. Um agente revisor, com contexto novo, confere contra a tarefa e a especificação antes do merge.
7. Só o orquestrador edita `docs/plano/00-indice.md`.

## Pare e pergunte ao dono quando
- a especificação e a tarefa se contradizem, ou uma regra de negócio não está escrita;
- for preciso mudar contrato ou esquema já usado por outra tarefa;
- a tarefa depender de certificado, impressora, SEFAZ ou do computador dele.

## Pronto significa
Testes nomeados passam, CI verde, critérios de aceite cumpridos um a um e revisão aprovada.
Nada de hardware ou SEFAZ é dado como pronto sem evidência enviada pelo dono.

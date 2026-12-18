# 11 — Telas QML (Kirigami + Kirigami Addons)

**Objetivo:** interface rápida para toque e teclado no caixa; QML só renderiza e dispara slots.
**Depende de:** cada tela depende do seu controller/model · **Fase:** 1–5, incremental · **Estado:** `Main.qml` com drawer e 6 páginas-placeholder.

## Regras gerais
- Importar tipos Python com `import KPdv` (plano 01).
- Alvos de toque ≥ 48 px (`Kirigami.Units.gridUnit * 3`); fonte mínima legível a 1 m do caixa.
- Nenhuma regra de negócio, nenhum formato de dinheiro: usar as `...Texto` dos models.
- Erros do backend chegam por sinal `erro(mensagem)` → `Kirigami.InlineMessage` (inline, não popup bloqueante) ou `showPassiveNotification`.
- Confirmação para ações destrutivas (cancelar item/pedido/nota) via `Kirigami.PromptDialog`.
- Tema claro/escuro herdados do sistema; não fixar cores — usar `Kirigami.Theme.*`.

## Atalhos globais (em `Main.qml`, `Shortcut {}` com `context: Qt.ApplicationShortcut`)
`F2` nova venda balcão · `F4` foca busca (propriedade `searchField` exposta pela VendaPage) · `F8` fechamento · `F9` emitir/imprimir NFC-e · `Esc` fecha overlay/volta.

## Tela a tela
| Tela | Entregas (ordem) | Backend |
|---|---|---|
| **Main** | Drawer; faixa de status no rodapé: SEFAZ online/offline, notas em contingência, jobs de impressão pendentes, turno aberto/fechado, usuário logado | `FiscalStatus`, `FilaImpressao`, `CaixaController` |
| **Login** (nova, plano 12) | Seleção de usuário + senha/PIN; bloqueio de tela por inatividade | `AuthController` |
| **MesasPage** | `GridLayout`/`GridView` de cards coloridos (livre/ocupada/fechamento) com total e tempo; botão "Venda rápida (F2)"; toque abre `VendaPage` | `MesasModel`, `PdvController` |
| **VendaPage** | Esquerda: `Kirigami.SearchField` (F4) + chips de categoria + grade de produtos; direita: comanda (lista do `CarrinhoModel`, totais fixos no rodapé); `Kirigami.OverlaySheet` para adicionais/observação/quantidade; botão **Enviar para cozinha** | `ProdutosModel`, `CarrinhoModel`, `PdvController` |
| **FechamentoPage** | `FormCard` com taxa de serviço (switch + %), desconto (R$/%), CPF na nota (máscara e validação), lista de pagamentos com teclado numérico grande, restante/troco em destaque, botão **Fechar e Emitir NFC-e (F9)**; resultado da emissão (autorizada/contingência/erro) em overlay com "Reimprimir" | `PdvController` |
| **CaixaPage** | Estado do turno; abrir (valor inicial); suprimento/sangria; resumo por forma de pagamento; fechamento com contagem e diferença | `CaixaController` |
| **NotasPage** | Lista com badges de status e filtros (período, status, número/chave); ações: reimprimir DANFE, reenviar contingência, cancelar (justificativa), exportar XMLs do mês (.zip), inutilizar | `NotasModel` (novo) |
| **CadastrosPage** (nova) | Abas Categorias / Produtos / Adicionais; formulário com campos fiscais agrupados e validação por campo | repos de cadastro (plano 03) |
| **ConfigPage** | `FormCard`: emitente, ambiente (produção exige confirmação dupla), série/próximo número, certificado A1 (seletor de arquivo + senha + validade), CSC, impressoras (+ teste), backup (destino, horário), usuários | `ConfigController` |

## Passos de implementação por tela
1. Criar o model/controller (plano correspondente) com slots mockados.
2. Montar a página com dados reais; testar com `QT_QPA_PLATFORM=offscreen` para smoke.
3. Ajustar teclado: ordem de foco (`KeyNavigation`), Enter adiciona, Esc cancela.
4. Revisar em 1366×768 (caixa comum) e em 1920×1080; tela touch.

## Critérios de aceite
- Um operador lança 10 itens e fecha uma venda só com teclado (F2, F4, digitar, Enter…, F8, F9).
- Nenhuma tela congela durante emissão/impressão; botões de ação ficam `enabled: false` enquanto uma operação está em curso (evita clique duplo = nota duplicada).
- Strings visíveis todas em PT-BR; preparar com `qsTr()` para i18n futura.

## Riscos
- `FormCard` exige `kirigami-addons` instalado como módulo QML do sistema (verificar com `check_env.py`).
- Listas grandes com delegates pesados: usar `ListView.reuseItems` e evitar `Layout` aninhado profundo nos delegates.

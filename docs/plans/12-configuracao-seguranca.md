# 12 — Configuração, usuários e segurança

**Objetivo:** configurar emitente/certificado/impressoras com segurança, autenticar operadores e proteger dados sensíveis.
**Depende de:** 02 · **Fase:** 1 (base) e 4 (certificado/CSC) · **Estado:** `ConfigController` é stub.

## Arquivos
`src/db/repos/config_emitente.py`, `src/db/repos/usuarios.py`, `src/domain/seguranca.py`, `src/controllers/config_controller.py`, `src/controllers/auth_controller.py` (novo), `src/qml/ConfigPage.qml`, `src/qml/LoginPage.qml` (novo), `tests/test_seguranca.py`.

## 1. Primeiro uso (assistente)
Sem registro em `config_emitente` → assistente em etapas: (1) criar usuário `admin`; (2) dados do emitente (CNPJ com validação, IE, CRT, endereço, código IBGE); (3) ambiente **Homologação** por padrão; (4) certificado A1; (5) CSC; (6) impressoras; (7) teste de impressão e de status da SEFAZ. Nada de produção sem concluir e sem confirmação explícita.

## 2. Certificado A1 e CSC
- Importar `.pfx` copiando para `data_dir()/certificados/` com `chmod 0600`; guardar o caminho em `caminho_certificado_a1`.
- **Senha do certificado no keyring do sistema** (`keyring`, Secret Service/KWallet), chave `kpdv/a1`; na coluna `senha_certificado_a1` guardar no máximo um marcador (`keyring:a1`), nunca a senha. Se o keyring não existir (máquina de caixa sem sessão gráfica completa), fallback explícito: arquivo `0600` fora do banco + aviso na UI.
- Validar ao importar: abrir o PFX (`cryptography.hazmat.primitives.serialization.pkcs12`), extrair CNPJ do titular, validade; **alertar** se CNPJ do certificado ≠ CNPJ do emitente ou se vence em < 30 dias (banner permanente a partir daí).
- CSC (`csc_id`, `csc_token`): campos mascarados na UI; não logar; não exportar em backups sem criptografia (plano 13).

## 3. Autenticação e papéis
- Papéis do schema: `admin`, `caixa`, `garcom`. Matriz mínima:

| Ação | garçom | caixa | admin |
|---|---|---|---|
| Lançar itens/enviar cozinha | ✔ | ✔ | ✔ |
| Aplicar desconto > X% | ✖ | ✔ | ✔ |
| Fechar comanda / emitir NFC-e | ✖ | ✔ | ✔ |
| Abrir/fechar caixa, sangria | ✖ | ✔ | ✔ |
| Cancelar item enviado / pedido | ✖ | ✔ (com motivo) | ✔ |
| Cancelar NFC-e, inutilizar | ✖ | ✔ | ✔ |
| Cadastros, usuários, config fiscal | ✖ | ✖ | ✔ |

- Senhas: `scrypt` (sal por usuário) em `domain/seguranca.py` (`hash_senha`, `verificar_senha` com `hmac.compare_digest`). Login rápido por **PIN** opcional (4–6 dígitos) com limite de tentativas (5 erros → bloqueio de 1 min, crescente).
- `AuthController.usuarioAtual` (Property) e função `exigir_papel(minimo)` usada pelos controllers — a checagem é no **backend**, nunca só ocultando botão no QML.
- Bloqueio de tela por inatividade (configurável, padrão 5 min) sem perder o carrinho.
- Auditoria: tabela `auditoria(id, usuario_id, acao, detalhe, criado_em)` (migração 003) para desconto, cancelamento, sangria, mudança de configuração, troca de ambiente.

## 4. Permissões de arquivo e processo
- `data_dir` `0700`; `pdv.db`, certificados e XMLs `0600` (já aplicado em `config.ensure_dirs` e `database.connect`).
- Rodar como usuário comum (nunca root); impressora via grupo `lp`/regra udev (plano geral seção 3).
- Rede: o app não abre portas; saída apenas para a SEFAZ (HTTPS). Documentar regra de firewall se houver.

## 5. Tela de configuração (`ConfigPage`)
Seções `FormCard`: Emitente · Fiscal (ambiente, série, próximo número — editar este exige confirmação e papel admin) · Certificado · CSC · Impressoras (com **Testar**) · Taxa de serviço/limites (`parametros`) · Backup · Usuários. Botão **Testar SEFAZ** chama `status_servico()`.

## Critérios de aceite
- `senha_certificado_a1` nunca aparece no banco nem em log (teste que varre o log e o dump do banco).
- Garçom não consegue fechar comanda mesmo chamando o slot direto (teste do controller com usuário garçom).
- Trocar para produção pede confirmação dupla e registra auditoria.

## Riscos
- Keyring indisponível em sessões sem D-Bus: tratar a exceção com fallback e mensagem, não travar o app.
- Backup do banco carrega CSC e dados fiscais: tratar o arquivo de backup como sensível.

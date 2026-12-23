# Etapa 0: Base

## T0.1 Esqueleto do projeto e CI
- **Depende de:** nada
- **Arquivos:** pyproject.toml, kpdv/**/__init__.py, .github/workflows/, scripts/check_env.py
- **Fazer:** Pacotes de CONTRATOS; ruff, mypy, pytest. CI com dois jobs: `testes` (sem Qt) e `qml` (contêiner Arch, offscreen) que carrega cada página e falha em qualquer aviso QML.
- **Testes:**
  - teste que falha se `dominio` importar PySide6, sqlite3 ou infra
- **Aceite:**
  - [ ] CI verde num projeto vazio
  - [ ] job `qml` falha com um QML quebrado de propósito (mostrar no PR)

## T0.2 Protótipos das telas para aprovação
- **Depende de:** T0.1
- **Arquivos:** prototipos/*.qml, scripts/capturar.py
- **Fazer:** Venda, Mesas, Cadastro, Notas e Configurações em Kirigami, só com dados falsos. CI gera PNG em 1366×768 de cada tela e dos diálogos de opções, pagamento e divisão.
- **Testes:**
  - cada protótipo carrega sem aviso
- **Aceite:**
  - [ ] o dono aprovou todas as capturas (registrar no índice); sem isso nenhuma tarefa de tela começa
  - [ ] nenhum texto cortado ou sobreposto em 1366×768

## T0.3 Domínio: dinheiro, cálculo e documento
- **Depende de:** T0.1
- **Arquivos:** kpdv/dominio/{dinheiro,calculo,documento,erros}.py, tests/dominio/
- **Fazer:** Implementar D1 a D7 com as assinaturas de CONTRATOS.
- **Testes:**
  - test_linha_por_peso_arredonda_meio_para_cima
  - test_taxa_calculada_depois_do_desconto
  - test_rateio_sempre_soma_o_valor (propriedade)
  - test_dividir_sobra_na_primeira
  - test_cpf_e_cnpj
- **Aceite:**
  - [ ] cobertura de 100% dos arquivos

## T0.4 Banco e migrações
- **Depende de:** T0.1
- **Arquivos:** kpdv/infra/db/{conexao.py,migracoes/}, tests/infra/
- **Fazer:** Copiar docs/schema.sql para 001_inicial.sql. Conexão com WAL, foreign_keys, transação `BEGIN IMMEDIATE` como gerenciador de contexto.
- **Testes:**
  - test_migracao_aplica_uma_vez
  - test_uma_comanda_aberta_por_mesa
  - test_rollback_nao_deixa_resto
- **Aceite:**
  - [ ] banco novo sobe do zero

## T0.5 Casca do aplicativo
- **Depende de:** T0.2, T0.4
- **Arquivos:** kpdv/__main__.py, kpdv/ui/, kpdv/ui/qml/Main.qml
- **Fazer:** Janela com a navegação aprovada; destinos sem função ainda NÃO aparecem. Estilo org.kde.desktop.
- **Testes:**
  - tests/ui/test_carrega.py
- **Aceite:**
  - [ ] abre sem avisos; Ctrl+Q fecha

## T0.6 AppImage
- **Depende de:** T0.5
- **Arquivos:** packaging/, .github/workflows/appimage.yml
- **Fazer:** Consultar o antigo `packaging/build.py` (branch vibe): PyInstaller no Arch com PySide6 do sistema; embutir QML do Kirigami e `org/kde/desktop`, `KDEPlasmaPlatformTheme6.so` e suas libs; excluir `gi`; AppRun define `QT_QPA_PLATFORMTHEME=kde` se vazio.
- **Testes:**
  - teste de fumaça: o AppImage abre offscreen no CI
- **Aceite:**
  - [ ] build falha (não só avisa) se faltar módulo QML ou o tema
  - [ ] dono confirma que abre com Breeze no Aurora

## T0.7 Prova do ACBrLibNFe
- **Depende de:** T0.1
- **Arquivos:** docs/adr/001-motor-fiscal.md, scripts/prova_acbr.py
- **Fazer:** Obter a lib (Demo ou compilada dos fontes), chamar via ctypes no Linux e dentro de um AppImage. Verificar licença, QR Code v3 e campos IBS/CBS. Se falhar, comparar alternativas e PARAR para o dono decidir.
- **Testes:**
  - script imprime a versão da lib
- **Aceite:**
  - [ ] ADR com evidência: funciona, ou não e por quê

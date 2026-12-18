# Plano Completo: PDV para Restaurante 100% Local (Linux + NFC-e)

Plano técnico e roadmap de implementação para construir do zero um sistema de Frente de Caixa (PDV) para restaurante, **100% local (sem dependência de nuvem)**, multiplataforma com foco em **Linux**, usando **Python, PySide6, Qt 6, Kirigami, Kirigami Addons e SQLite**, com emissão de **NFC-e (modelo 65)** e impressão térmica **ESC/POS**.

---

## 1. Visão Geral e Premissas

- **Operação 100% local:** cardápio, mesas, comandas, pedidos, caixa, histórico de vendas, certificados e XMLs ficam armazenados exclusivamente na máquina do estabelecimento. A internet só é usada no instante da transmissão da NFC-e para a SEFAZ (com contingência off-line se a rede cair).
- **Foco em Linux:** compatível com distribuições modernas (Arch/Manjaro, openSUSE, Ubuntu/Debian com Qt 6) e empacotável via Flatpak ou pacote nativo.
- **Conformidade fiscal (Brasil / Paraíba):**
  - Emissão de **NFC-e (modelo 65)** via webservices da SEFAZ (na Paraíba, via SVRS).
  - **Substituição da ECF:** a antiga impressora fiscal lacrada (ECF) saiu de cena. A inteligência fiscal fica no software (assinatura XML com certificado digital A1), e o comprovante (**DANFE NFC-e**) é impresso em **impressora térmica não fiscal de 80 mm (ESC/POS)**.
  - **Reforma Tributária (NT 2025.002):** previsão dos campos de **IBS e CBS** já no esquema de produtos e notas (obrigatórios em 2026 para regime regular e estendidos ao Simples Nacional/MEI em 2027).

---

## 2. Stack Tecnológica e Arquitetura

| Camada | Tecnologia escolhida | Papel |
| :--- | :--- | :--- |
| Linguagem | Python 3.11+ | Regras de negócio, persistência, threads e integração fiscal |
| Interface (UI) | PySide6 + Qt 6 (QML) | Motor gráfico acelerado e ponte Python ↔ QML (`@QmlElement`) |
| Design System | Kirigami + Kirigami Addons | Layout adaptativo (desktop touch no caixa e telas menores), `PageStack` e `FormCard` |
| Banco local | SQLite 3 (modo `WAL`) | Persistência transacional local sem servidor de banco separado |
| Motor fiscal local | **ACBrLibNFe (`.so` Linux via `ctypes`)** ou **PyNFe** | Assinatura com certificado `.pfx` (A1), validação de schema, envio à SEFAZ, contingência e cancelamento |
| Impressão térmica | **ACBrLibPosPrinter** ou **python-escpos** | Impressão ESC/POS em bobina 80 mm (USB, Serial ou TCP/IP porta `9100`) |

### Escolha do motor fiscal local

- **ACBrLib (`.so` Linux via `ctypes`):** recomendada para produção real. Já encapsula **NFC-e**, **contingência off-line**, **cancelamento**, **inutilização**, **DANFE NFC-e com QR Code** (`ACBrLibPosPrinter`) e atualizações frequentes de Notas Técnicas (incluindo Reforma Tributária).
- **PyNFe + python-escpos (Python puro):** boa alternativa se você preferir zero binários externos e controle absoluto sobre XML e layout de impressão, aceitando o esforço extra de montar o DANFE e acompanhar atualizações de schema manualmente.

### Fluxo arquitetural

1. **QML (Kirigami + Kirigami Addons):** apenas renderiza telas, captura toques/atalhos de teclado e dispara comandos para objetos Python.
2. **Core PySide6 (`QObject` / `@QmlElement` / `QAbstractListModel`):** gerencia estado do carrinho, mesas, caixa e validações.
3. **Worker threads (`QThreadPool` / `QRunnable`):** executam transmissão à SEFAZ e impressão ESC/POS fora da thread da UI para nunca travar o caixa.
4. **SQLite + Sistema de arquivos local:** grava vendas e estado fiscal de forma atômica, e arquiva todos os XMLs em `~/.local/share/pdv-restaurante/xml/AAAA-MM/`.

---

## 3. Preparação do Ambiente Linux

> **Regra de ouro:** não misture `PySide6` instalado via `pip` com `Kirigami` instalado pelo sistema operacional. Use os pacotes da distro (ou um `venv` com `--system-site-packages`) para garantir a mesma versão do Qt 6.

### Pacotes do sistema

- **Arch / Manjaro:**
  ```bash
  sudo pacman -S pyside6 kirigami kirigami-addons qqc2-desktop-style sqlite
  ```
- **openSUSE:**
  ```bash
  sudo zypper install python3-pyside6 kf6-kirigami-devel kf6-qqc2-desktop-style
  ```
- **Ubuntu / Debian (Qt 6 / Plasma 6):**
  ```bash
  sudo apt install python3-pyside6.qtqml python3-pyside6.qtquick \
    qml6-module-org-kde-kirigami qml6-module-org-kde-kirigamiaddons-formcard \
    qml6-module-org-kde-desktop
  ```

### Variáveis de ambiente essenciais na inicialização

No `src/main.py`, antes de instanciar o `QQmlApplicationEngine`:

```python
import os
os.environ.setdefault("QT_QUICK_CONTROLS_STYLE", "org.kde.desktop")
```

Se usar `venv`, adicione o caminho dos módulos QML do sistema no engine:

```python
engine.addImportPath("/usr/lib/qt6/qml")
```

### Permissão USB para impressoras térmicas (sem rodar como `root`)

Crie `/etc/udev/rules.d/99-impressora-termica.rules` substituindo `XXXX`/`YYYY` pelos IDs obtidos via `lsusb`:

```udev
SUBSYSTEM=="usb", ATTRS{idVendor}=="XXXX", ATTRS{idProduct}=="YYYY", MODE="0660", GROUP="lp"
```

Depois adicione o usuário do caixa ao grupo `lp` e recarregue as regras:

```bash
sudo usermod -aG lp $USER
sudo udevadm control --reload-rules && sudo udevadm trigger
```

*(Se a impressora estiver conectada via Ethernet/Wi-Fi na porta `9100`, nenhuma regra `udev` é necessária.)*

---

## 4. Estrutura do Repositório

```text
pdv-restaurante/
├── pyproject.toml
├── README.md
├── libs/                              # Binários ACBrLib .so (64-bit) quando usar ACBr
├── src/
│   ├── main.py                        # Bootstrap Qt 6, estilo KDE, init SQLite e engine QML
│   ├── config.py                      # Diretórios XDG (~/.local/share/pdv-restaurante/)
│   ├── db/
│   │   ├── database.py                # Conexão SQLite (WAL), migrações e backup .backup
│   │   └── migrations/
│   │       └── 001_initial.sql        # Schema completo
│   ├── models/
│   │   ├── mesas_model.py             # QAbstractListModel de mesas/comandas
│   │   ├── produtos_model.py          # QAbstractListModel com busca e filtro por categoria
│   │   └── carrinho_model.py          # QAbstractListModel dos itens da venda atual
│   ├── controllers/
│   │   ├── pdv_controller.py          # @QmlElement: fluxo de pedido, mesa e pagamento
│   │   ├── caixa_controller.py        # @QmlElement: abertura, sangria, suprimento, fechamento
│   │   └── config_controller.py       # @QmlElement: A1 (.pfx), CSC, impressoras, série NFC-e
│   ├── services/
│   │   ├── fiscal_service.py          # Abstração para ACBrLibNFe (.so) ou PyNFe
│   │   ├── fiscal_worker.py           # QRunnable para envio/reprocessamento de contingência
│   │   ├── printer_service.py         # ESC/POS (USB/TCP 9100) ou ACBrLibPosPrinter
│   │   └── backup_service.py          # Backup diário consistente do SQLite + XMLs
│   └── qml/
│       ├── Main.qml                   # Kirigami.ApplicationWindow + GlobalDrawer + PageStack
│       ├── MesasPage.qml              # Mapa/grid de mesas e comandas
│       ├── VendaPage.qml              # Busca rápida, adicionais e resumo da comanda
│       ├── FechamentoPage.qml         # Pagamento dividido, CPF na nota e emissão NFC-e
│       ├── CaixaPage.qml              # Turno atual, sangria, suprimento e fechamento
│       ├── NotasPage.qml              # Histórico NFC-e, contingência, reimpressão e cancelamento
│       └── ConfigPage.qml             # Kirigami Addons (FormCard) para A1, CSC e impressoras
└── tests/
    ├── test_db.py
    ├── test_carrinho.py
    └── test_fiscal_payload.py
```

---

## 5. Modelagem do Banco de Dados (SQLite)

### Configurações obrigatórias ao abrir a conexão

```sql
PRAGMA journal_mode = WAL;
PRAGMA synchronous = NORMAL;
PRAGMA foreign_keys = ON;
PRAGMA busy_timeout = 5000;
```

### Schema inicial (`001_initial.sql`)

```sql
CREATE TABLE IF NOT EXISTS config_emitente (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    razao_social TEXT NOT NULL,
    nome_fantasia TEXT NOT NULL,
    cnpj TEXT NOT NULL,
    inscricao_estadual TEXT NOT NULL,
    crt INTEGER NOT NULL,                    -- 1=Simples, 2=Simples exc., 3=Regime Normal
    uf TEXT NOT NULL DEFAULT 'PB',
    codigo_municipio_ibge TEXT NOT NULL,     -- Ex.: João Pessoa = 2507507
    logradouro TEXT NOT NULL,
    numero TEXT NOT NULL,
    bairro TEXT NOT NULL,
    cep TEXT NOT NULL,
    ambiente INTEGER NOT NULL DEFAULT 2,     -- 1=Produção, 2=Homologação
    serie_nfce INTEGER NOT NULL DEFAULT 1,
    proximo_numero_nfce INTEGER NOT NULL DEFAULT 1,
    csc_id TEXT,
    csc_token TEXT,
    caminho_certificado_a1 TEXT,
    senha_certificado_a1 TEXT,               -- Proteger com keyring do sistema quando possível
    impressora_caixa_tipo TEXT DEFAULT 'tcp',-- 'usb' | 'tcp' | 'serial'
    impressora_caixa_destino TEXT,           -- Ex.: '192.168.1.50:9100' ou '/dev/usb/lp0'
    impressora_cozinha_tipo TEXT DEFAULT 'tcp',
    impressora_cozinha_destino TEXT
);

CREATE TABLE IF NOT EXISTS usuarios (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nome TEXT NOT NULL,
    login TEXT NOT NULL UNIQUE,
    senha_hash TEXT NOT NULL,
    papel TEXT NOT NULL CHECK (papel IN ('admin', 'caixa', 'garcom')),
    ativo INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS categorias (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nome TEXT NOT NULL,
    ordem INTEGER NOT NULL DEFAULT 0,
    setor_impressao TEXT NOT NULL DEFAULT 'cozinha' -- 'cozinha' | 'bar' | 'nenhum'
);

CREATE TABLE IF NOT EXISTS produtos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    categoria_id INTEGER NOT NULL REFERENCES categorias(id),
    codigo_interno TEXT UNIQUE,
    codigo_barras TEXT,                      -- GTIN/EAN ou 'SEM GTIN'
    nome TEXT NOT NULL,
    unidade TEXT NOT NULL DEFAULT 'UN',
    preco_centavos INTEGER NOT NULL,         -- Sempre inteiro em centavos
    ativo INTEGER NOT NULL DEFAULT 1,
    -- Campos fiscais NFC-e
    ncm TEXT NOT NULL,
    cest TEXT,
    cfop TEXT NOT NULL DEFAULT '5102',
    origem INTEGER NOT NULL DEFAULT 0,
    csosn_ou_cst TEXT NOT NULL,              -- Ex.: '102' (Simples) ou '00' (Normal)
    aliquota_icms REAL NOT NULL DEFAULT 0,
    aliquota_pis REAL NOT NULL DEFAULT 0,
    aliquota_cofins REAL NOT NULL DEFAULT 0,
    -- Reforma Tributária (NT 2025.002 - IBS/CBS)
    cst_ibs_cbs TEXT,
    c_class_trib TEXT,
    aliquota_ibs REAL DEFAULT 0,
    aliquota_cbs REAL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS adicionais (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    categoria_id INTEGER REFERENCES categorias(id),
    nome TEXT NOT NULL,
    preco_centavos INTEGER NOT NULL DEFAULT 0,
    ativo INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS mesas (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    numero INTEGER NOT NULL UNIQUE,
    identificacao TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'livre' CHECK (status IN ('livre', 'ocupada', 'fechamento'))
);

CREATE TABLE IF NOT EXISTS caixa_turnos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    usuario_abertura_id INTEGER NOT NULL REFERENCES usuarios(id),
    usuario_fechamento_id INTEGER REFERENCES usuarios(id),
    aberto_em TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    fechado_em TEXT,
    valor_inicial_centavos INTEGER NOT NULL DEFAULT 0,
    valor_fechamento_informado_centavos INTEGER,
    status TEXT NOT NULL DEFAULT 'aberto' CHECK (status IN ('aberto', 'fechado'))
);

CREATE TABLE IF NOT EXISTS caixa_movimentos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    turno_id INTEGER NOT NULL REFERENCES caixa_turnos(id),
    tipo TEXT NOT NULL CHECK (tipo IN ('suprimento', 'sangria')),
    valor_centavos INTEGER NOT NULL,
    motivo TEXT,
    criado_em TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE TABLE IF NOT EXISTS pedidos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    mesa_id INTEGER REFERENCES mesas(id),
    turno_id INTEGER REFERENCES caixa_turnos(id),
    tipo TEXT NOT NULL CHECK (tipo IN ('salao', 'balcao', 'delivery')),
    status TEXT NOT NULL DEFAULT 'aberto' CHECK (status IN ('aberto', 'fechado', 'cancelado')),
    cliente_cpf_cnpj TEXT,
    subtotal_centavos INTEGER NOT NULL DEFAULT 0,
    desconto_centavos INTEGER NOT NULL DEFAULT 0,
    acrescimo_centavos INTEGER NOT NULL DEFAULT 0, -- Ex.: taxa de serviço 10%
    total_centavos INTEGER NOT NULL DEFAULT 0,
    criado_em TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    fechado_em TEXT
);

CREATE TABLE IF NOT EXISTS itens_pedido (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    pedido_id INTEGER NOT NULL REFERENCES pedidos(id) ON DELETE CASCADE,
    produto_id INTEGER NOT NULL REFERENCES produtos(id),
    quantidade REAL NOT NULL,
    preco_unitario_centavos INTEGER NOT NULL,
    desconto_centavos INTEGER NOT NULL DEFAULT 0,
    observacao TEXT,
    impresso_cozinha INTEGER NOT NULL DEFAULT 0,
    criado_em TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE TABLE IF NOT EXISTS pagamentos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    pedido_id INTEGER NOT NULL REFERENCES pedidos(id) ON DELETE CASCADE,
    forma TEXT NOT NULL,                     -- 'dinheiro', 'credito', 'debito', 'pix', 'vr'
    codigo_tpag TEXT NOT NULL,               -- Tabela SEFAZ: 01, 03, 04, 17, 10...
    valor_centavos INTEGER NOT NULL,
    troco_centavos INTEGER NOT NULL DEFAULT 0,
    bandeira TEXT,
    codigo_autorizacao TEXT,                 -- Para cartões/TEF
    criado_em TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE TABLE IF NOT EXISTS notas_fiscais (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    pedido_id INTEGER NOT NULL REFERENCES pedidos(id),
    modelo INTEGER NOT NULL DEFAULT 65,      -- 65 = NFC-e
    serie INTEGER NOT NULL,
    numero INTEGER NOT NULL,
    ambiente INTEGER NOT NULL,               -- 1=Prod, 2=Homolog
    tipo_emissao INTEGER NOT NULL DEFAULT 1, -- 1=Normal, 9=Contingência off-line
    chave_acesso TEXT UNIQUE,
    protocolo TEXT,
    status TEXT NOT NULL CHECK (status IN (
        'pendente', 'autorizada', 'contingencia', 'rejeitada', 'cancelada', 'inutilizada'
    )),
    codigo_status_sefaz TEXT,
    motivo_sefaz TEXT,
    url_qrcode TEXT,
    caminho_xml TEXT,
    emitida_em TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    UNIQUE (serie, numero, ambiente, modelo)
);

CREATE TABLE IF NOT EXISTS fila_impressao (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    destino TEXT NOT NULL,                   -- 'caixa' | 'cozinha' | 'bar'
    conteudo_escpos BLOB NOT NULL,
    tentativas INTEGER NOT NULL DEFAULT 0,
    status TEXT NOT NULL DEFAULT 'pendente' CHECK (status IN ('pendente', 'impresso', 'erro')),
    ultimo_erro TEXT,
    criado_em TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);
```

> **Dica de precisão financeira:** armazene todos os valores monetários como `INTEGER` em **centavos** (ex.: R$ 19,90 = `1990`) para eliminar erros de ponto flutuante em somas, descontos e pagamentos divididos.

---

## 6. Regras Fiscais e Fluxo de Emissão NFC-e (SEFAZ-PB)

1. **Credenciamento e CSC:**
   - Emita/adquira um **certificado digital e-CNPJ tipo A1** (`.pfx`).
   - Confirme na SEFAZ-PB o credenciamento como emissor de NFC-e (automático para CNAE de varejo).
   - Gere o **CSC (ID + Token)** no portal da SEFAZ-PB para assinatura do QR Code.
2. **Identificação do consumidor:**
   - CPF é opcional, mas obrigatório na Paraíba para notas acima de **R$ 500,00** (e sempre que o cliente solicitar para o programa Nota Cidadã).
3. **Contingência off-line (`tpEmis = 9`):**
   - Na Paraíba, a contingência aceita é a **off-line**.
   - Se houver timeout de rede ou indisponibilidade da SEFAZ: gere o XML localmente com `tpEmis=9`, imprima o cupom com o aviso de contingência e QR Code específico, salve com status `contingencia` e dispare um `QTimer` (ex.: a cada 5 minutos) para transmitir à SEFAZ em até **24 horas** após o retorno da internet.
4. **Eventos obrigatórios:**
   - **Cancelamento:** permitido em até **30 minutos** após a autorização (na PB).
   - **Inutilização de numeração:** quando houver salto na sequência de números da NFC-e, inutilize até o dia 10 do mês seguinte.
5. **Validação de pagamentos (cartões e Pix):**
   - Preencha corretamente o código `tPag` (`01` dinheiro, `03` crédito, `04` débito, `17` Pix) e os dados de integração do cartão (`tpIntegra`, CNPJ da credenciadora, bandeira e autorização quando aplicável).
6. **Guarda de XMLs:**
   - Armazene os XMLs autorizados e cancelados por no mínimo **5 anos**, organizados por mês (`xml/2026-12/`), com rotina simples de exportação em `.zip` para envio ao contador.

---

## 7. Impressão Térmica ESC/POS e Cozinha

- **Separação de fluxos:**
  - **Cozinha / Bar:** imprime apenas os itens novos (`impresso_cozinha = 0`) com quantidade, nome, adicionais e observação (ex.: *"sem cebola"*), em fonte grande.
  - **Caixa (DANFE NFC-e):** imprime o resumo exigido pela SEFAZ: dados do emitente, itens, totais, forma de pagamento, troco, **chave de acesso de 44 dígitos**, protocolo de autorização (ou texto de contingência) e **QR Code**.
- **Fila persistente (`fila_impressao`):** se a impressora ficar sem papel ou desligada, o pedido **não se perde** — o registro permanece `pendente` no SQLite e pode ser reimpresso com um toque.
- **Conexão recomendada:** prefira impressoras com porta **Ethernet (TCP/IP `9100`)** para cozinha e bar, pois permitem cabos longos sem perda de sinal USB e funcionam sem driver no Linux.

---

## 8. Design das Telas (Kirigami + Kirigami Addons)

| Tela | Componentes Kirigami / Addons | Funcionalidades |
| :--- | :--- | :--- |
| `Main.qml` | `Kirigami.ApplicationWindow`, `GlobalDrawer`, `PageStack` | Navegação principal, indicador de status da internet/SEFAZ e fila de contingência |
| `MesasPage.qml` | `Kirigami.ScrollablePage`, `GridLayout` de cards | Visão colorida de mesas livres, ocupadas e em fechamento; botão de venda rápida (balcão) |
| `VendaPage.qml` | `Kirigami.SearchField`, `ListView`, `Kirigami.OverlaySheet` | Busca por nome/código, adicionais, observação e botão *Enviar para cozinha* |
| `FechamentoPage.qml` | `FormCard.FormCard`, `FormCard.FormTextFieldDelegate` | Taxa de serviço, desconto, pagamento dividido, CPF do cliente e botão *Fechar e Emitir NFC-e* |
| `CaixaPage.qml` | `FormCard.FormCard`, `Kirigami.InlineMessage` | Abertura de turno, sangria, suprimento e fechamento com conferência de valores |
| `NotasPage.qml` | `ListView`, `Kirigami.SearchField`, badges de status | Lista de NFC-e, reenvio de contingência, reimpressão de DANFE, cancelamento e exportação de XMLs |
| `ConfigPage.qml` | `org.kde.kirigamiaddons.formcard` (`FormCard`) | Upload do `.pfx`, senha do A1, CSC, série/número, impressoras (teste de impressão) e backup |

### Atalhos de teclado recomendados (para agilidade no caixa)

- `F2`: Nova venda rápida / balcão
- `F4`: Focar busca de produto
- `F8`: Ir para fechamento / pagamento
- `F9`: Emitir e imprimir NFC-e
- `Esc`: Fechar modal / voltar

---

## 9. Roadmap de Implementação (6 Fases)

### Fase 1 — Fundação e Interface Básica (Semanas 1–2)
- [ ] Configurar ambiente Linux com PySide6, Qt 6, Kirigami e Kirigami Addons
- [ ] Criar estrutura do projeto e inicialização do `QQmlApplicationEngine` com `org.kde.desktop`
- [ ] Implementar `db/database.py` com `WAL`, `foreign_keys` e migração `001_initial.sql`
- [ ] Criar telas base (`Main.qml`, `ConfigPage.qml` com `FormCard` e `MesasPage.qml`)

### Fase 2 — Operação de Restaurante Offline (Semanas 3–4)
- [ ] CRUD de categorias, produtos (já com campos fiscais) e adicionais
- [ ] Implementar `ProdutosModel`, `MesasModel` e `CarrinhoModel` (`QAbstractListModel`)
- [ ] Fluxo completo de abrir mesa → adicionar itens → salvar pedido → fechar comanda
- [ ] Suporte a pagamento dividido, desconto, acréscimo (10%) e cálculo de troco em centavos
- [ ] Fluxo de caixa: abertura, sangria, suprimento e fechamento de turno

### Fase 3 — Impressão Térmica no Linux (Semana 5)
- [ ] Configurar regra `udev` (USB) e suporte TCP/IP porta `9100`
- [ ] Implementar `printer_service.py` com fila persistente no SQLite (`fila_impressao`)
- [ ] Imprimir comanda de produção separada por setor (cozinha/bar)
- [ ] Adicionar botão de teste de impressora na `ConfigPage.qml`

### Fase 4 — Motor Fiscal NFC-e Local (Semanas 6–7)
- [ ] Integrar **ACBrLibNFe (`.so`)** via `ctypes` (ou `PyNFe`) dentro de `QRunnable`
- [ ] Carregar certificado A1 (`.pfx`), CSC e ambiente de homologação a partir de `config_emitente`
- [ ] Gerar XML, assinar, transmitir à SEFAZ e gravar chave/protocolo/XML em disco e no SQLite
- [ ] Imprimir **DANFE NFC-e** com QR Code na impressora térmica 80 mm

### Fase 5 — Contingência, Eventos e Reforma Tributária (Semana 8)
- [ ] Implementar emissão em **contingência off-line (`tpEmis=9`)** com reenvio automático em `QTimer`
- [ ] Implementar cancelamento de NFC-e (respeitando janela de 30 minutos) e inutilização de numeração
- [ ] Validar campos de **IBS e CBS** junto ao contador conforme regime tributário da empresa
- [ ] Criar tela `NotasPage.qml` com filtros, reimpressão e exportação mensal de XMLs (`.zip`)

### Fase 6 — Hardening, Backup e Empacotamento (Semanas 9–10)
- [ ] Implementar backup automático diário usando a API `.backup` do SQLite + cópia dos XMLs
- [ ] Adicionar log rotativo local (`logging.handlers.RotatingFileHandler`) sem gravar senhas do A1
- [ ] Executar testes completos em ambiente de homologação
- [ ] Empacotar para instalação nos caixas Linux (Flatpak com runtime KDE ou pacote `.deb`/`.rpm`)

---

## 10. Checklist de Homologação e Go-Live

- [ ] Venda simples à vista em dinheiro com troco (NFC-e autorizada)
- [ ] Venda com pagamento dividido (ex.: metade Pix, metade crédito)
- [ ] Venda com CPF na nota e acima de R$ 500,00
- [ ] Venda com desconto no item, desconto no total e taxa de serviço (10%)
- [ ] Cancelamento dentro do prazo de 30 minutos (verificar evento vinculado no XML)
- [ ] Simulação de queda de internet: emissão em contingência `tpEmis=9` e transmissão após reconectar
- [ ] Impressão de comanda de cozinha + DANFE NFC-e com QR Code legível pelo celular
- [ ] Troca de ambiente (`2` → `1`), série e próximo número validadas com o contador
- [ ] Backup e restauração completa do `pdv.db` testados em pasta limpa

---

## 11. Segurança e Backup Local

- **Permissões de arquivo:** mantenha o certificado `.pfx` e o arquivo de banco em `~/.local/share/pdv-restaurante/` com permissão `0600`.
- **Backup 3-2-1 adaptado para operação local:** no fechamento de cada turno, gere um snapshot consistente do SQLite + XMLs novos do dia e copie para um segundo destino físico (ex.: pendrive dedicado ou outro computador na rede local via `rsync`/Samba).
- **Recuperação de falha de energia:** o modo `WAL` do SQLite evita corrupção do banco em quedas bruscas de luz; sempre use um nobreak simples no computador do caixa.
- **Atualizações fiscais:** mantenha o arquivo de configuração e o módulo `fiscal_service.py` isolados do restante do código para facilitar atualizações de binários `.so` (ACBrLib) ou schemas XML da SEFAZ sem mexer na UI.

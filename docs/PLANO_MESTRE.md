# Plano Mestre de Evolução Profissional — kPDV (Local-First)

> **Base de partida:** kPDV v4 (com os 9 patches de segurança em andamento), stack `Python + PySide6 + Qt 6 + Kirigami + Kirigami Addons + SQLite`, execução **100% local em Linux** (sem nuvem obrigatória).  
> **Schema atual:** migrações `001_initial.sql` a `006_correcoes_fiscais.sql`. Todas as novas migrações começam em `007_...`.  
> **Objetivo:** preencher todas as lacunas funcionais, operacionais, fiscais e de hardware para transformar o kPDV em um sistema profissional pronto para restaurantes de balcão, salão e delivery próprio.

---

## 1. Visão Geral das Fases e Marcos

| Fase | Foco | Meta operacional | Migrações | Pré-requisito |
| :--- | :--- | :--- | :--- | :--- |
| **Fase 1** | Salão e Cozinha de Combate | Piloto real em salão pequeno | `007_salao_cozinha.sql` | Patches de segurança v4 |
| **Fase 2** | Caixa Cego, Leitura X/Z, Relatórios e Restauração | Operação diária do dono/gerente | `008_financeiro_caixa.sql` | Fase 1 |
| **Fase 3** | Fiscal Avançado (NF-e 55, IBS/CBS UI, Pré-venda) | Conformidade fiscal completa | `009_fiscal_avancado.sql` | Fase 1 |
| **Fase 4** | Estoque, Compras (XML) e Ficha Técnica | Controle real de CMV e ruptura | `010_estoque_compras.sql` | Fase 2 |
| **Fase 5** | Periféricos Profissionais (Gaveta, Balança, Leitor) | Self-service, padaria e giro rápido | — | Fase 1 |
| **Fase 6** | Delivery Próprio Local e KDS na Rede Local (LAN) | Operação multi-estação sem nuvem | `011_delivery_kds.sql` | Fases 1 e 4 |
| **Fase 7** | Empacotamento Linux, Testes de Carga e Go-Live | Instalação repetível e resiliente | `012_indices_e_manutencao.sql` | Fases 1–6 |

---

## 2. Fase 1 — Salão e Cozinha de Combate

Fecha as lacunas que mais derrubam o atendimento em horário de pico: mudar mesa, juntar comandas, dividir conta, cancelar item já enviado à cozinha com aviso impresso e dar fluidez ao atendimento via teclado/touch.

### 2.1 Migração `007_salao_cozinha.sql`

```sql
-- 007_salao_cozinha.sql — comandas, divisão de conta, histórico de mesas e setores

-- Permite múltiplas comandas/subcontas por mesa (ou comanda nominal sem mesa)
ALTER TABLE pedidos ADD COLUMN comanda_codigo TEXT;
ALTER TABLE pedidos ADD COLUMN pessoas_qtd INTEGER NOT NULL DEFAULT 1;
ALTER TABLE pedidos ADD COLUMN observacao_geral TEXT;

-- Histórico de transferências e junções de mesa para auditoria
CREATE TABLE IF NOT EXISTS pedidos_transferencias (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    pedido_origem_id INTEGER NOT NULL REFERENCES pedidos(id),
    pedido_destino_id INTEGER REFERENCES pedidos(id),
    mesa_origem_id INTEGER REFERENCES mesas(id),
    mesa_destino_id INTEGER REFERENCES mesas(id),
    tipo TEXT NOT NULL CHECK (tipo IN ('transferir_mesa', 'juntar_mesas', 'separar_item')),
    usuario_id INTEGER NOT NULL REFERENCES usuarios(id),
    motivo TEXT,
    criado_em TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

-- Registro de pagamentos parciais (permite dividir conta por pessoa ou item)
CREATE TABLE IF NOT EXISTS conta_divisoes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    pedido_id INTEGER NOT NULL REFERENCES pedidos(id) ON DELETE CASCADE,
    numero_parcela INTEGER NOT NULL,
    descricao TEXT,                           -- Ex.: "Pessoa 1" ou "Mesa 04 - Itens"
    valor_centavos INTEGER NOT NULL,
    status TEXT NOT NULL DEFAULT 'pendente' CHECK (status IN ('pendente', 'pago')),
    pagamento_id INTEGER REFERENCES pagamentos(id),
    criado_em TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

-- Controle de quem enviou e quem cancelou cada item
ALTER TABLE itens_pedido ADD COLUMN usuario_lancamento_id INTEGER REFERENCES usuarios(id);
ALTER TABLE itens_pedido ADD COLUMN usuario_cancelamento_id INTEGER REFERENCES usuarios(id);
ALTER TABLE itens_pedido ADD COLUMN setor_impressao TEXT DEFAULT 'cozinha';
ALTER TABLE itens_pedido ADD COLUMN enviado_cozinha_em TEXT;

CREATE INDEX IF NOT EXISTS idx_pedidos_comanda ON pedidos(comanda_codigo, status);
CREATE INDEX IF NOT EXISTS idx_divisoes_pedido ON conta_divisoes(pedido_id, status);
CREATE INDEX IF NOT EXISTS idx_transf_origem ON pedidos_transferencias(pedido_origem_id);
```

### 2.2 Regras de domínio (`src/domain/salao.py` — novo)

- **`calcular_divisao_igual(total_centavos: int, pessoas: int) -> list[int]`**
  - Sempre dividir com aritmética inteira: `base, resto = divmod(total_centavos, pessoas)`.
  - Distribuir `+1` centavo para as primeiras `resto` parcelas (ex.: `R$ 100,00 / 3 = [3334, 3333, 3333]`).
  - Validar `pessoas >= 2` e `total_centavos > 0`.
- **`calcular_divisao_por_itens(itens: list[ItemCalc], ids_selecionados: set[int], desconto_pct: float, taxa_servico_pct: float) -> int`**
  - Recalcular subtotal dos itens selecionados + adicionais vinculados (`itens_pedido_adicionais`), aplicando desconto proporcional e taxa de serviço sem erro de arredondamento.
- **`validar_transferencia(origem: Pedido, destino: Mesa | None) -> None`**
  - Impedir transferência de pedido `fechado` ou `cancelado`.
  - Se `destino` estiver `livre`, apenas atualiza `pedidos.mesa_id` e os status das duas mesas.
  - Se `destino` estiver `ocupada`, o fluxo correto é **junção de mesas** (confirmação explícita na UI).

### 2.3 Repositórios e Serviços

- **`src/db/repos/mesas.py` / `src/db/repos/pedidos.py`:**
  - `transferir_mesa(conn, pedido_id, mesa_destino_id, usuario_id, motivo)` — tudo dentro de uma única transação `BEGIN IMMEDIATE`: move `mesa_id`, libera mesa origem, ocupa mesa destino, grava `pedidos_transferencias` e `auditoria`.
  - `juntar_pedidos(conn, pedido_origem_id, pedido_destino_id, usuario_id, motivo)` — move todos os `itens_pedido` ativos da origem para o destino (preservando `impresso_cozinha = 1` para **não reimprimir** pratos já na cozinha!), recalcula totais do destino, marca origem como `cancelado` com motivo `"juntado ao pedido #X"`, libera mesa origem, grava `pedidos_transferencias` e `auditoria`.
  - `transferir_item(conn, item_id, pedido_destino_id, usuario_id)` — permite mover um único prato/bebida de uma mesa para outra.
  - `cancelar_item_pos_envio(conn, item_id, usuario_id, motivo)` — mantém o registro (não faz `DELETE`), preenche `cancelado_em`, `motivo_cancelamento`, `usuario_cancelamento_id`, recalcula totais do pedido e retorna o item para enfileirar ticket de cancelamento na cozinha.
  - `dividir_conta_igual(...)` e `marcar_parcela_paga(...)`.
- **`src/services/escpos_layout.py`:**
  - Adicionar `ticket_cancelamento_cozinha(mesa, pedido_id, item, motivo, usuario, agora, codepage="cp860") -> bytes`: cabeçalho em negrito e tamanho dobrado `*** CANCELADO ***`, nome do item, quantidade, observação original, mesa/comanda, motivo e operador.
  - Adicionar `ticket_transferencia_cozinha(mesa_origem, mesa_destino, pedido_id, codepage="cp860") -> bytes`: avisa a cozinha que a mesa mudou (evita garçom entregar prato na mesa errada).
  - Adicionar `conferencia_mesa(emitente, mesa, pedido, itens, totais, pessoas_qtd, codepage="cp860") -> bytes`: pré-conta legível com aviso explícito `"NAO E DOCUMENTO FISCAL"`, total com/sem 10% e valor por pessoa.
- **`src/services/printer_service.py`:**
  - Rotear fila por setor (`cozinha`, `bar`, `caixa`) usando `categorias.setor_impressao` (já existente no schema `001_initial.sql`). Fallback para `cozinha` se `bar` não estiver configurado.

### 2.4 Controllers e Telas QML

- **`src/controllers/pdv_controller.py`:**
  - Novos slots: `transferirMesa(mesa_destino_id, motivo)`, `juntarMesas(mesa_destino_id, motivo)`, `moverItemParaMesa(item_id, mesa_destino_id)`, `cancelarItem(item_id, motivo)` (exigindo `supervisor_auth` de uso único se `impresso_cozinha == 1`), `imprimirConferenciaMesa()`, `definirPessoas(qtd)`, `calcularDivisaoIgual(qtd)`, `calcularDivisaoPorItens(item_ids)`.
  - Atalhos de busca rápida: `buscarProdutos(termo)` (filtra por nome, `codigo_interno` ou `codigo_barras`).
- **`src/qml/MesasPage.qml`:**
  - Exibir tempo aberta, valor parcial, quantidade de pessoas e badge visual para mesas em `fechamento`.
  - Menu contextual por mesa: *Abrir*, *Conferência*, *Transferir*, *Juntar com...*.
- **`src/qml/VendaPage.qml`:**
  - Campo de busca sempre acessível por atalho (`F2` ou `/`), navegação por setas + `Enter` + `Esc`.
  - Botão de quantidade rápida (`+`/`-`) e observação direta no item (ex.: *"sem cebola"*, *"bem passado"*).
  - Ao remover item com `impresso_cozinha == 1`, abrir diálogo obrigatório de motivo + autorização do supervisor e enfileirar `ticket_cancelamento_cozinha`.
- **`src/qml/FechamentoPage.qml`:**
  - Aba/modo **Pagamento único / misto** (já existente) + modo **Dividir conta** (por igual ou selecionando itens).
  - Bloquear fechamento enquanto restar saldo `> 0`.

### 2.5 Critérios de aceite (Fase 1)

- [ ] Juntar mesa A (com 2 itens já impressos) na mesa B não gera segunda impressão na cozinha e gera exatamente 1 ticket de aviso de transferência.
- [ ] Cancelar item já enviado à cozinha exige supervisor, mantém histórico no SQLite, recalcula o pedido e enfileira ticket `*** CANCELADO ***`.
- [ ] Dividir `R$ 100,00` por 3 gera parcelas que somam exatamente `10000` centavos.
- [ ] Impressão de pré-conta contém o texto claro `"NAO E DOCUMENTO FISCAL"`.

---

## 3. Fase 2 — Caixa Cego, Leitura X/Z, Relatórios e Restauração

Dá ao dono controle financeiro confiável no fim de cada turno e elimina o maior risco operacional local: perder o banco sem conseguir restaurar pela interface.

### 3.1 Migração `008_financeiro_caixa.sql`

```sql
-- 008_financeiro_caixa.sql — conferência por forma de pagamento no fechamento e metas

CREATE TABLE IF NOT EXISTS caixa_fechamento_formas (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    turno_id INTEGER NOT NULL REFERENCES caixa_turnos(id) ON DELETE CASCADE,
    forma TEXT NOT NULL,                      -- 'dinheiro', 'credito', 'debito', 'pix', 'vr', 'va'
    esperado_centavos INTEGER NOT NULL,
    informado_centavos INTEGER NOT NULL,
    diferenca_centavos INTEGER NOT NULL,      -- informado - esperado
    UNIQUE (turno_id, forma)
);

CREATE TABLE IF NOT EXISTS despesas_caixa (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    turno_id INTEGER REFERENCES caixa_turnos(id),
    categoria TEXT NOT NULL,                  -- 'fornecedor', 'gas', 'frete', 'limpeza', 'outros'
    descricao TEXT NOT NULL,
    valor_centavos INTEGER NOT NULL,
    pago_em TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    usuario_id INTEGER NOT NULL REFERENCES usuarios(id),
    observacao TEXT
);

INSERT OR IGNORE INTO parametros (chave, valor) VALUES
    ('caixa_cego_ativo', '1'),
    ('alerta_diferenca_caixa_centavos', '500'); -- R$ 5,00

CREATE INDEX IF NOT EXISTS idx_despesas_pago ON despesas_caixa(pago_em);
```

### 3.2 Funcionalidades e Implementação

1. **Modo Caixa Cego (`caixa_cego_ativo = 1`):**
   - No `CaixaPage.qml`, quando o operador (papel `caixa`) for fechar o turno, **ocultar** `dinheiroEsperado`, `vendasDinheiro`, `vendasCartao` e `vendasPix`.
   - O operador informa quanto contou por forma de pagamento (ou cédulas/moedas no helper de contagem de gaveta).
   - Só após confirmar o fechamento (ou com login `admin`), o sistema revela a divergência (`informado - esperado`) em `caixa_fechamento_formas`.
2. **Relatório X (parcial, sem fechar) e Relatório Z (fechamento definitivo do turno):**
   - Novo layout em `src/services/escpos_layout.py`: `relatorio_turno_xz(emitente, turno, resumo_formas, movimentos, cancelamentos, diferencas=None, tipo="X") -> bytes`.
   - Conteúdo: data/hora, operador, valor inicial, vendas por forma, total de sangrias/suprimentos, quantidade e valor de cancelamentos/descontos, dinheiro esperado em gaveta e (no Z) conferência e quebra/sobra.
   - Botão **Imprimir Leitura X** e opção **Imprimir Z automaticamente ao fechar**.
3. **Relatórios Gerenciais Locais (`src/controllers/relatorios_controller.py` + `src/qml/RelatoriosPage.qml`):**
   - **Vendas por período** (hoje, ontem, 7 dias, 30 dias, intervalo customizado): faturamento bruto, descontos, taxa de serviço, ticket médio, quantidade de pedidos e NFC-es emitidas.
   - **Vendas por forma de pagamento** (gráfico simples em QML/Canvas ou tabela proporcional).
   - **Curva ABC / Produtos mais vendidos** (por quantidade e por receita).
   - **Vendas por operador / garçom** (facilita fechamento de comissão da taxa de serviço).
   - **Auditoria de cancelamentos e descontos** (itens cancelados após envio, pedidos cancelados, descontos acima de `desconto_grande_percentual`).
   - **Exportação CSV** (UTF-8 com BOM, separador `;` para abrir direto no Excel/LibreOffice Calc BR) com validação de caminho e permissão `admin`.
4. **Restauração de Backup via UI (`src/services/backup_service.py` + `src/qml/ConfigPage.qml`):**
   - Adicionar `listar_backups(diretorio) -> list[dict]` (nome, data, tamanho, status de `integrity_check`).
   - Adicionar `restaurar_backup(caminho_backup: Path, destino_db: Path) -> None`:
     1. Validar `verificar_integridade(caminho_backup)` **antes** de tocar no banco ativo.
     2. Fechar conexões abertas e criar snapshot de segurança `pdv-pre-restore-<timestamp>.db`.
     3. Restaurar para arquivo temporário `.tmp`, executar `PRAGMA integrity_check` novamente e fazer troca atômica (`os.replace`).
     4. Exigir papel `admin` + confirmação explícita digitando `"RESTAURAR"` + registro em `auditoria`.
     5. Reiniciar a conexão SQLite ou orientar reinício limpo da aplicação.
   - Adicionar **backup automático ao fechar turno** e em diretório externo configurável (ex.: pendrive USB montado em `/media/...`).

### 3.3 Critérios de aceite (Fase 2)

- [ ] No modo caixa cego, o papel `caixa` não consegue ver o esperado via UI nem via slot do controller antes de concluir o fechamento.
- [ ] Exportação CSV abre corretamente no LibreOffice Calc preservando acentos e vírgula decimal.
- [ ] Restauração de backup corrompido é recusada sem alterar o banco ativo; restauração válida cria backup `pre-restore` automático antes da troca.

---

## 4. Fase 3 — Fiscal Avançado (NF-e 55, IBS/CBS na UI e Robustez SEFAZ)

Complementa o núcleo NFC-e já implementado para que o restaurante atenda empresas/eventos (NF-e modelo 55), fique pronto para a Reforma Tributária (NT 2025.002 — IBS/CBS) e tenha controle completo de contingência e contabilidade.

### 4.1 Migração `009_fiscal_avancado.sql`

```sql
-- 009_fiscal_avancado.sql — suporte a NF-e modelo 55 e clientes PJ/PF

CREATE TABLE IF NOT EXISTS clientes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    tipo TEXT NOT NULL CHECK (tipo IN ('PF', 'PJ')),
    cpf_cnpj TEXT NOT NULL UNIQUE,
    nome_razao_social TEXT NOT NULL,
    nome_fantasia TEXT,
    indicador_ie INTEGER NOT NULL DEFAULT 9,  -- 1=Contribuinte, 2=Isento, 9=Não contribuinte
    inscricao_estadual TEXT,
    telefone TEXT,
    email TEXT,
    cep TEXT,
    logradouro TEXT,
    numero TEXT,
    complemento TEXT,
    bairro TEXT,
    municipio TEXT,
    codigo_municipio_ibge TEXT,
    uf TEXT DEFAULT 'PB',
    criado_em TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

ALTER TABLE pedidos ADD COLUMN cliente_id INTEGER REFERENCES clientes(id);
ALTER TABLE config_emitente ADD COLUMN serie_nfe INTEGER NOT NULL DEFAULT 1;
ALTER TABLE config_emitente ADD COLUMN proximo_numero_nfe INTEGER NOT NULL DEFAULT 1;
ALTER TABLE config_emitente ADD COLUMN nfe_habilitada INTEGER NOT NULL DEFAULT 0;

CREATE INDEX IF NOT EXISTS idx_clientes_nome ON clientes(nome_razao_social);
CREATE INDEX IF NOT EXISTS idx_clientes_telefone ON clientes(telefone);
```

### 4.2 Implementações

1. **Campos IBS/CBS na interface (`src/qml/CadastrosPage.qml`):**
   - Expor os campos já presentes no banco (`cst_ibs_cbs`, `c_class_trib`, `aliquota_ibs`, `aliquota_cbs`) em uma seção recolhível *"Reforma Tributária (IBS/CBS)"* no formulário de produto.
   - Validar contra `src/domain/ibs_cbs.py` quando o parâmetro `ibs_cbs_obrigatorio = '1'`.
2. **Emissão de NF-e modelo 55 (para empresas/eventos):**
   - Estender `src/domain/fiscal_payload.py` com `montar_payload_nfe55(emitente, cliente, pedido, itens, pagamentos)` (exigindo endereço completo do destinatário, IE ou indicador `9`, `modelo=55`).
   - Adicionar método `emitir_nfe55(...)` no protocolo do motor fiscal (`src/services/motores/acbr.py`) mantendo a mesma máquina de estados e tratamento de erros sem vazar segredos.
   - Opção no `FechamentoPage.qml` / `NotasPage.qml`: *"Emitir NF-e (CNPJ)"* selecionando/cadastrando cliente.
   - Adicionar geração de **PDF do DANFE A4** (via ACBrLib ou template local) para envio por e-mail/impressão comum.
3. **Painel de Contingência e Alertas de Prazo (`src/qml/NotasPage.qml`):**
   - Banner fixo no topo do app quando houver notas em `contingencia`, mostrando a idade da nota mais antiga frente ao parâmetro `prazo_transmissao_contingencia_h` (24 h na PB).
   - Alerta para **inutilização de numeração** pendente (até o dia 10 do mês seguinte).
   - Botão **Fechamento do Contador**: gera ZIP do mês com XMLs autorizados, XMLs de cancelamento, XMLs de inutilização e um `resumo-mensal.csv` com chave, número, série, modelo, status, valor e CFOP (validando `ano_mes` por regex `^\d{4}-(0[1-9]|1[0-2])$`).
4. **Cuidados fiscais específicos de restaurante:**
   - Permitir configurar **emissão automática** ao fechar venda (`emitir_nfce_automatico = '1'`).
   - Garantir que `pagamento dividido` grave cada `tPag` correto (`01` dinheiro, `03` crédito, `04` débito, `17` Pix, `10` VA, `11` VR) com soma exata de `vNF` e `vTroco`.
   - Conferir validade do certificado A1 no boot e alertar em `Main.qml` / `DiagnosticoPage.qml` com 30, 15 e 7 dias antes do vencimento.

### 4.3 Critérios de aceite (Fase 3)

- [ ] Emissão em homologação (SEFAZ-PB) de NFC-e com pagamento misto (Dinheiro + Pix + Cartão) autoriza sem rejeição de totalização.
- [ ] Produtos com `cst_ibs_cbs` e `c_class_trib` salvam, persistem e aparecem no payload quando `ibs_cbs_obrigatorio = '1'`.
- [ ] ZIP do contador contém apenas o mês selecionado, com XMLs de venda, cancelamento, inutilização e CSV resumo batendo centavo a centavo com o relatório de vendas.

---

## 5. Fase 4 — Estoque, Compras (XML) e Ficha Técnica

Transforma o kPDV de um emissor de caixa em ferramenta de controle de margem e CMV (Custo de Mercadoria Vendida), 100% offline.

### 5.1 Migração `010_estoque_compras.sql`

```sql
-- 010_estoque_compras.sql — insumos, ficha técnica, movimentação e compras por XML

CREATE TABLE IF NOT EXISTS insumos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nome TEXT NOT NULL,
    unidade TEXT NOT NULL DEFAULT 'UN',       -- 'UN', 'KG', 'G', 'L', 'ML'
    estoque_atual REAL NOT NULL DEFAULT 0,
    estoque_minimo REAL NOT NULL DEFAULT 0,
    custo_medio_centavos INTEGER NOT NULL DEFAULT 0, -- custo por unidade
    ativo INTEGER NOT NULL DEFAULT 1
);

-- Receita do produto: quais insumos e em qual quantidade são baixados por unidade vendida
CREATE TABLE IF NOT EXISTS ficha_tecnica_itens (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    produto_id INTEGER NOT NULL REFERENCES produtos(id) ON DELETE CASCADE,
    insumo_id INTEGER NOT NULL REFERENCES insumos(id),
    quantidade REAL NOT NULL,                 -- Ex.: 0.150 para 150g de carne
    fator_perda_pct REAL NOT NULL DEFAULT 0,  -- Ex.: 10 para 10% de cocção/apara
    UNIQUE (produto_id, insumo_id)
);

-- Permite baixar insumo também quando um adicional é vendido (ex.: bacon extra)
CREATE TABLE IF NOT EXISTS adicional_insumos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    adicional_id INTEGER NOT NULL REFERENCES adicionais(id) ON DELETE CASCADE,
    insumo_id INTEGER NOT NULL REFERENCES insumos(id),
    quantidade REAL NOT NULL,
    UNIQUE (adicional_id, insumo_id)
);

-- Produto simples de revenda (ex.: lata de refrigerante) pode apontar direto para um insumo
ALTER TABLE produtos ADD COLUMN controla_estoque INTEGER NOT NULL DEFAULT 0;
ALTER TABLE produtos ADD COLUMN custo_centavos INTEGER NOT NULL DEFAULT 0;

CREATE TABLE IF NOT EXISTS estoque_movimentos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    insumo_id INTEGER NOT NULL REFERENCES insumos(id),
    tipo TEXT NOT NULL CHECK (tipo IN ('entrada_compra', 'saida_venda', 'estorno_cancelamento', 'ajuste', 'perda')),
    quantidade REAL NOT NULL,                 -- sempre positiva; o sinal depende do tipo
    custo_unitario_centavos INTEGER,
    referencia_tipo TEXT,                     -- 'pedido', 'compra', 'inventario'
    referencia_id INTEGER,
    usuario_id INTEGER REFERENCES usuarios(id),
    motivo TEXT,
    criado_em TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE TABLE IF NOT EXISTS fornecedores (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    cnpj TEXT NOT NULL UNIQUE,
    razao_social TEXT NOT NULL,
    nome_fantasia TEXT,
    telefone TEXT,
    email TEXT
);

CREATE TABLE IF NOT EXISTS compras_xml (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    fornecedor_id INTEGER REFERENCES fornecedores(id),
    chave_nfe TEXT NOT NULL UNIQUE,
    numero_nfe TEXT,
    serie TEXT,
    emitida_em TEXT,
    valor_total_centavos INTEGER NOT NULL,
    caminho_xml TEXT,
    importada_em TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    usuario_id INTEGER NOT NULL REFERENCES usuarios(id)
);

CREATE TABLE IF NOT EXISTS compras_mapeamento_produtos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    fornecedor_cnpj TEXT NOT NULL,
    codigo_produto_fornecedor TEXT NOT NULL,
    insumo_id INTEGER NOT NULL REFERENCES insumos(id),
    fator_conversao REAL NOT NULL DEFAULT 1,  -- Ex.: 1 caixa = 12 unidades
    UNIQUE (fornecedor_cnpj, codigo_produto_fornecedor)
);

CREATE INDEX IF NOT EXISTS idx_mov_insumo ON estoque_movimentos(insumo_id, criado_em);
CREATE INDEX IF NOT EXISTS idx_ficha_produto ON ficha_tecnica_itens(produto_id);
```

### 5.2 Regras de Negócio

- **Baixa automática na venda:** ao fechar o pedido (na mesma transação do fechamento), para cada item ativo com `controla_estoque = 1`, baixar `quantidade_vendida * ficha.quantidade * (1 + fator_perda_pct / 100)`.
- **Estorno no cancelamento:** se o pedido fechado/nota for cancelado, gerar `estorno_cancelamento` com referência ao pedido para recompor o saldo.
- **Custo médio ponderado (CMP):** ao importar XML de compra, atualizar:
  $$\text{custo\_medio\_novo} = \frac{(\text{estoque\_pos} \times \text{custo\_atual}) + (\text{qtd\_entrada} \times \text{custo\_entrada})}{\text{estoque\_pos} + \text{qtd\_entrada}}$$
  *(quando `estoque_atual <= 0`, assumir o custo da nova entrada)*.
- **Importador de XML de NF-e de fornecedor (`src/services/importador_nfe_compra.py`):**
  - Parse seguro usando `defusedxml` (ou `xml.etree.ElementTree` sem entidades externas/DTD).
  - Previne importação duplicada via `chave_nfe UNIQUE`.
  - Lembra o vínculo `fornecedor_cnpj + cProd -> insumo_id + fator_conversao` para que a segunda compra seja automática.
- **CMV e margem na tela de produtos (`CadastrosPage.qml`):** mostrar custo calculado pela ficha técnica vs preço de venda (`margem %`) e alerta visual quando um insumo estiver abaixo de `estoque_minimo`.
- **Tela `src/qml/EstoquePage.qml`:** abas *Insumos & Saldo*, *Ficha Técnica*, *Importar XML* e *Ajuste / Perda / Inventário*.

### 5.3 Critérios de aceite (Fase 4)

- [ ] Vender 2 hambúrgueres com ficha técnica de 150 g de carne e 10% de perda baixa exatamente `330 g` (`0.330 kg`).
- [ ] Cancelar a venda estorna exatamente `0.330 kg`.
- [ ] Tentar importar o mesmo XML de compra duas vezes é bloqueado com mensagem clara.

---

## 6. Fase 5 — Periféricos Profissionais

Essencial para padarias, restaurantes self-service por quilo e lanchonetes de alto giro.

### 6.1 Gaveta de dinheiro (`src/services/escpos_layout.py`)

```python
def abrir_gaveta(pino: int = 0, t_on: int = 25, t_off: int = 250) -> bytes:
    """ESC p m t1 t2 — aciona pulso elétrico da gaveta ligada à impressora térmica."""
    pino_byte = 0 if pino == 0 else 1
    return ESC + b"p" + bytes([pino_byte, t_on, t_off])
```

- Disparar automaticamente quando houver pagamento em `dinheiro` ou manualmente pelo botão *Abrir Gaveta* em `CaixaPage.qml` (com registro em `auditoria` se acionado fora de venda).

### 6.2 Leitor de código de barras (USB HID)

- Leitores USB HID funcionam como teclado; adicionar em `VendaPage.qml` um detector de leitura rápida (digitação contínua terminada em `Enter` em menos de 100 ms) para:
  - Buscar produto exato em `produtos.codigo_barras`.
  - Se o código começar com **`2`** e tiver 13 dígitos (etiqueta de balança de self-service), decodificar automaticamente **código interno + peso ou preço** conforme configuração de máscara (`2CCCCPPPPPPD` ou `2CCCCWWWWWW D`), com validação do dígito verificador EAN-13.

### 6.3 Balança de checkout serial/USB (`src/services/balanca_service.py` — novo)

- Suportar protocolos mais comuns no Brasil: **Toledo (P03/P05/Prix)** e **Filizola (BP/CS)** via `pyserial` em worker thread (sem travar a UI).
- Configuração em `ConfigPage.qml`: porta (`/dev/ttyUSB0` ou `/dev/ttyS0`), baud rate (ex.: `9600` ou `2400`), protocolo e botão *Testar leitura de peso*.
- Em `VendaPage.qml`: quando `produto.unidade == 'KG'`, oferecer botão *Capturar peso* e preencher `quantidade` em kg com precisão de 3 casas decimais.

### 6.4 TEF / Maquininha (arquitetura pronta sem acoplamento)

- Manter `pagamentos.bandeira` e `pagamentos.codigo_autorizacao` obrigatórios (ou configuráveis) quando o pagamento for cartão em modo POS avulso.
- Definir interface `TefProvider(Protocol)` em `src/services/tef_service.py` (`iniciar_pagamento`, `confirmar`, `desfazer`, `cancelar`) para permitir plugar futuramente SiTef/PayGo/Stone local sem reescrever `FechamentoPage.qml`.

---

## 7. Fase 6 — Delivery Próprio Local e KDS na Rede Local (LAN)

Expande o restaurante para entregas próprias e monitor de cozinha sem violar o requisito **sem nuvem**.

### 7.1 Migração `011_delivery_kds.sql`

```sql
-- 011_delivery_kds.sql — delivery próprio e fila/status de preparo na cozinha

CREATE TABLE IF NOT EXISTS entregadores (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nome TEXT NOT NULL,
    telefone TEXT,
    veiculo TEXT,
    ativo INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS bairros_entrega (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nome TEXT NOT NULL UNIQUE,
    taxa_centavos INTEGER NOT NULL DEFAULT 0,
    tempo_estimado_min INTEGER NOT NULL DEFAULT 40,
    ativo INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS entregas (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    pedido_id INTEGER NOT NULL UNIQUE REFERENCES pedidos(id) ON DELETE CASCADE,
    cliente_id INTEGER REFERENCES clientes(id),
    entregador_id INTEGER REFERENCES entregadores(id),
    bairro_id INTEGER REFERENCES bairros_entrega(id),
    endereco_snapshot TEXT NOT NULL,
    taxa_entrega_centavos INTEGER NOT NULL DEFAULT 0,
    troco_para_centavos INTEGER,
    status TEXT NOT NULL DEFAULT 'novo' CHECK (status IN (
        'novo', 'em_preparo', 'pronto', 'saiu_entrega', 'entregue', 'cancelado'
    )),
    saiu_em TEXT,
    entregue_em TEXT
);

-- Status de preparo por item para o monitor KDS
ALTER TABLE itens_pedido ADD COLUMN status_preparo TEXT NOT NULL DEFAULT 'pendente'
    CHECK (status_preparo IN ('pendente', 'em_preparo', 'pronto', 'entregue', 'cancelado'));
ALTER TABLE itens_pedido ADD COLUMN pronto_em TEXT;

CREATE INDEX IF NOT EXISTS idx_entregas_status ON entregas(status);
CREATE INDEX IF NOT EXISTS idx_itens_preparo ON itens_pedido(status_preparo, setor_impressao);
```

### 7.2 Delivery Próprio (`src/qml/DeliveryPage.qml`)

- Aproveitar `pedidos.tipo = 'delivery'` (já suportado no schema `001_initial.sql`).
- Visão em colunas (Kanban local): *Novo* → *Em preparo* → *Pronto* → *Saiu para entrega* → *Entregue*.
- Busca rápida de cliente por telefone (autopreenche endereço e taxa do bairro).
- Impressão de via de entrega (nome, telefone, endereço, ponto de referência, itens, forma de pagamento e troco para levar).
- Acerto de entregador no fim do turno: soma de entregas realizadas, total de taxas e dinheiro a prestar contas.

### 7.3 KDS Local em Rede (LAN, sem internet)

- **Opção mais simples e robusta:** pequeno servidor HTTP/WebSocket local embutido (`asyncio`/`ThreadingHTTPServer` ou `FastAPI` opcional se empacotado) escutando **apenas na LAN** (`bind` configurável, token de pareamento local gerado no caixa).
- A cozinha abre uma tela KDS em qualquer tablet/TV com navegador ou monitor secundário Linux apontando para `http://<ip-do-caixa>:8080/kds`.
- Exibe tickets ordenados por tempo de espera com código de cor (verde < 10 min, amarelo 10–20 min, vermelho > 20 min), agrupados por setor (`cozinha`/`bar`).
- Ao marcar item como *Pronto*, atualiza `itens_pedido.status_preparo` e notifica o caixa/salão.
- **Requisito de segurança:** desativado por padrão; só liga em `ConfigPage.qml`, exige token aleatório e permite revogar acesso.

---

## 8. Fase 7 — Empacotamento Linux, Resiliência e Go-Live

### 8.1 Migração `012_indices_e_manutencao.sql`

- Índices compostos para relatórios pesados (`pedidos(status, fechado_em)`, `notas_fiscais(ambiente, emitida_em, status)`).
- Rotina periódica segura em `DiagnosticoPage.qml`: `PRAGMA wal_checkpoint(TRUNCATE)`, `PRAGMA integrity_check` e `VACUUM` (executável apenas com turno fechado e backup prévio).

### 8.2 Empacotamento e Instalação Linux

- Pacote `.deb` (Debian/Ubuntu/Mint) ou script de instalação verificável que:
  - Respeite bibliotecas do sistema para `PySide6 + Kirigami + Kirigami Addons` (sem misturar Qt do `pip` com Kirigami do `apt`).
  - Instale `QT_QUICK_CONTROLS_STYLE=org.kde.desktop` no `.desktop` launcher.
  - Adicione arquivo `/etc/udev/rules.d/99-kpdv-impressora.rules` (grupo `lp`/`dialout`) para USB/Serial sem rodar como `root`.
  - Garanta `chmod 700` no diretório de dados/backups/XMLs e `chmod 600` no `.db` e arquivo de segredos fallback.

### 8.3 Testes de Homologação e Stress Antes do Go-Live

- **Simulação de turno completo:** abrir caixa → abrir 15 mesas → juntar 2 → transferir 1 → cancelar item já impresso → dividir conta de 1 mesa por 3 → fechar balcão com pagamento misto → simular queda de internet (contingência `tpEmis=9`) → voltar internet e reenviar → tirar Leitura X → fechar caixa cego e conferir Z → exportar ZIP mensal do contador.
- **Simulação de falha física:** desligar impressora térmica no meio do envio (deve reter na `fila_impressao` e reimprimir ao religar); matar o processo `SIGKILL` com venda aberta (SQLite WAL deve manter integridade sem perda de itens confirmados).
- **Meta de testes automatizados:** instalar `pytest` no ambiente de CI local e cobrir todos os novos domínios (`salao`, `divisao`, `caixa_cego`, `estoque/CMP`, `EAN-13 balança`, `delivery`).

---

## 9. Ordem Recomendada de Execução (1 Desenvolvedor)

| Sprint | Duração estimada | Escopo | Entrega visível |
| :--- | :--- | :--- | :--- |
| **1** | 1 semana | Fase 1 (domínio, repos e cancelamento cozinha) | Transferir/juntar mesa + ticket cancelamento |
| **2** | 1 semana | Fase 1 (QML, divisão de conta, pré-conta, busca rápida) | **Piloto local pronto para salão pequeno** |
| **3** | 1 semana | Fase 2 (caixa cego, Leitura X/Z, restauração de backup UI) | Operação segura de turnos e recuperação |
| **4** | 1 semana | Fase 2 (relatórios gerenciais + exportação CSV) | Visão diária/mensal do dono |
| **5** | 1,5 semana | Fase 3 (UI IBS/CBS, alertas contingência/certificado, ZIP contador, NF-e 55) | Conformidade fiscal plena |
| **6** | 2 semanas | Fase 4 (insumos, ficha técnica, baixa/estorno, importador XML fornecedor) | Controle de estoque e CMV |
| **7** | 1 semana | Fase 5 (gaveta, código de barras/EAN-13, balança serial, interface TEF) | Suporte completo a periféricos |
| **8** | 2 semanas | Fase 6 (delivery próprio + KDS LAN opcional) | Operação multi-estação sem nuvem |
| **9** | 1 semana | Fase 7 (empacotamento Linux, `udev`, testes de falha e homologação) | **Versão 1.0 Profissional** |

---

## 10. Matriz de Rastreabilidade (Buraco → Solução → Pronto)

| Buraco encontrado na v4 | Fase / Arquivo principal | Critério objetivo de "Pronto" |
| :--- | :--- | :--- |
| Sem transferir/juntar mesa | Fase 1 (`007`, `repos/pedidos.py`, `MesasPage.qml`) | Transação atômica + sem reimpressão na cozinha |
| Sem divisão de conta | Fase 1 (`domain/salao.py`, `FechamentoPage.qml`) | Soma exata de centavos + pagamento parcial persistido |
| Sem ticket de cancelamento cozinha | Fase 1 (`escpos_layout.py`, `pdv_controller.py`) | Exige motivo + supervisor + enfileira `*** CANCELADO ***` |
| Sem modo caixa cego nem X/Z | Fase 2 (`008`, `CaixaPage.qml`, `escpos_layout.py`) | Operador não vê esperado antes de fechar; Z impresso |
| Restauração de backup sem UI | Fase 2 (`backup_service.py`, `ConfigPage.qml`) | Integrity check + snapshot `pre-restore` + troca atômica |
| Sem relatórios gerenciais | Fase 2 (`relatorios_controller.py`, `RelatoriosPage.qml`) | Período, forma, curva ABC, operador + CSV |
| Sem NF-e modelo 55 | Fase 3 (`009`, `fiscal_payload.py`, `acbr.py`) | Emite e autoriza mod. 55 em homologação |
| IBS/CBS fora da UI | Fase 3 (`CadastrosPage.qml`) | Campos editáveis e validados quando obrigatório |
| Sem estoque / ficha técnica | Fase 4 (`010`, `EstoquePage.qml`) | Baixa na venda, estorno no cancelamento, CMP atualizado |
| Sem entrada por XML de fornecedor | Fase 4 (`importador_nfe_compra.py`) | Parse seguro, deduplicação por chave, mapeamento salvo |
| Sem gaveta / balança / EAN-13 | Fase 5 (`escpos_layout.py`, `balanca_service.py`) | Pulso gaveta + leitura peso real + etiqueta `2...` |
| Sem delivery próprio / KDS | Fase 6 (`011`, `DeliveryPage.qml`, KDS LAN) | Kanban local + tela de cozinha com token LAN |
| Empacotamento / `udev` manual | Fase 7 (`.deb` / script + `99-kpdv-impressora.rules`) | Instalação limpa em Linux sem `root` para imprimir |
